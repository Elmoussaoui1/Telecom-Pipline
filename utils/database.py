"""
Database Utilities for Telecom Pipeline
Connection pooling and common database operations
"""
import os
import logging
from contextlib import contextmanager
from typing import Optional, Dict, Any, List
import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor

logger = logging.getLogger(__name__)

# Database configuration from environment
DB_CONFIG = {
    "host": os.getenv("POSTGRES_HOST", "localhost"),
    "port": int(os.getenv("POSTGRES_PORT", "5432")),
    "database": os.getenv("POSTGRES_DB", "telecom_db"),
    "user": os.getenv("POSTGRES_USER", "admin"),
    "password": os.getenv("POSTGRES_PASSWORD", "admin123"),
}


class DatabasePool:
    """
    Singleton database connection pool.
    Provides thread-safe database connections.
    """
    _instance = None
    _pool = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._pool is None:
            self._initialize_pool()
    
    def _initialize_pool(self, min_connections: int = 2, max_connections: int = 10):
        """Initialize the connection pool"""
        try:
            self._pool = pool.ThreadedConnectionPool(
                min_connections,
                max_connections,
                **DB_CONFIG
            )
            logger.info(f"Database pool initialized: {DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}")
        except Exception as e:
            logger.error(f"Failed to initialize database pool: {e}")
            raise
    
    def get_connection(self):
        """Get a connection from the pool"""
        return self._pool.getconn()
    
    def return_connection(self, connection):
        """Return a connection to the pool"""
        self._pool.putconn(connection)
    
    def close_all(self):
        """Close all connections in the pool"""
        if self._pool:
            self._pool.closeall()
            logger.info("Database pool closed")


# Global pool instance
_db_pool: Optional[DatabasePool] = None


def get_db_pool() -> DatabasePool:
    """Get the global database pool instance"""
    global _db_pool
    if _db_pool is None:
        _db_pool = DatabasePool()
    return _db_pool


@contextmanager
def get_db_connection():
    """
    Context manager for database connections.
    Automatically returns connection to pool on exit.
    
    Usage:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM customers")
    """
    pool = get_db_pool()
    conn = pool.get_connection()
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        logger.error(f"Database error: {e}")
        raise
    finally:
        pool.return_connection(conn)


@contextmanager
def get_db_cursor(dict_cursor: bool = True):
    """
    Context manager for database cursor.
    
    Args:
        dict_cursor: If True, returns results as dictionaries
        
    Usage:
        with get_db_cursor() as cur:
            cur.execute("SELECT * FROM customers WHERE status = %s", ('active',))
            rows = cur.fetchall()
    """
    with get_db_connection() as conn:
        cursor_factory = RealDictCursor if dict_cursor else None
        cur = conn.cursor(cursor_factory=cursor_factory)
        try:
            yield cur
        finally:
            cur.close()


def execute_query(query: str, params: tuple = None, fetch: bool = True) -> Optional[List[Dict]]:
    """
    Execute a query and optionally fetch results.
    
    Args:
        query: SQL query to execute
        params: Query parameters
        fetch: If True, fetch and return results
        
    Returns:
        List of results as dictionaries, or None if fetch=False
    """
    with get_db_cursor() as cur:
        cur.execute(query, params)
        if fetch:
            return cur.fetchall()
        return None


def execute_many(query: str, params_list: List[tuple]) -> int:
    """
    Execute a query with multiple parameter sets.
    
    Args:
        query: SQL query to execute
        params_list: List of parameter tuples
        
    Returns:
        Number of rows affected
    """
    with get_db_cursor() as cur:
        cur.executemany(query, params_list)
        return cur.rowcount


def insert_record(table: str, data: Dict[str, Any]) -> Optional[int]:
    """
    Insert a record into a table.
    
    Args:
        table: Table name
        data: Dictionary of column names and values
        
    Returns:
        ID of inserted record, or None
    """
    columns = ", ".join(data.keys())
    placeholders = ", ".join(["%s"] * len(data))
    query = f"INSERT INTO {table} ({columns}) VALUES ({placeholders}) RETURNING *"
    
    with get_db_cursor() as cur:
        cur.execute(query, tuple(data.values()))
        result = cur.fetchone()
        return result.get('id') if result else None


def batch_insert(table: str, records: List[Dict[str, Any]], batch_size: int = 1000) -> int:
    """
    Insert multiple records in batches.
    
    Args:
        table: Table name
        records: List of record dictionaries
        batch_size: Number of records per batch
        
    Returns:
        Total number of records inserted
    """
    if not records:
        return 0
    
    total_inserted = 0
    columns = ", ".join(records[0].keys())
    placeholders = ", ".join(["%s"] * len(records[0]))
    query = f"INSERT INTO {table} ({columns}) VALUES ({placeholders})"
    
    with get_db_cursor() as cur:
        for i in range(0, len(records), batch_size):
            batch = records[i:i + batch_size]
            params_list = [tuple(r.values()) for r in batch]
            cur.executemany(query, params_list)
            total_inserted += len(batch)
            logger.info(f"Inserted batch of {len(batch)} records into {table}")
    
    return total_inserted


def get_active_customers() -> List[Dict]:
    """Get all active customers"""
    return execute_query(
        "SELECT * FROM customers WHERE status = 'active'"
    )


def get_product_rates(rate_plan_id: Optional[int] = None) -> List[Dict]:
    """
    Get product rates, optionally filtered by rate plan.
    
    Args:
        rate_plan_id: Optional rate plan ID to filter by
    """
    if rate_plan_id:
        return execute_query(
            "SELECT * FROM product_rates WHERE rate_plan_id = %s",
            (rate_plan_id,)
        )
    return execute_query("SELECT * FROM product_rates")


def check_database_health() -> Dict[str, Any]:
    """
    Check database health and return status.
    
    Returns:
        Dictionary with health status information
    """
    try:
        with get_db_cursor() as cur:
            cur.execute("SELECT 1")
            cur.execute("SELECT COUNT(*) as count FROM customers")
            customer_count = cur.fetchone()["count"]
            
            cur.execute("SELECT COUNT(*) as count FROM rated_usage")
            usage_count = cur.fetchone()["count"]
            
            return {
                "status": "healthy",
                "customers": customer_count,
                "rated_usage": usage_count,
                "connection": "ok"
            }
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return {
            "status": "unhealthy",
            "error": str(e),
            "connection": "failed"
        }
