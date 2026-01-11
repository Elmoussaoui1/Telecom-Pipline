"""
Data Quality Metrics Module
Tracks and reports on data quality throughout the pipeline
"""
import os
import json
import logging
import threading
from datetime import datetime
from collections import defaultdict
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class DataQualityMetrics:
    """
    Tracks data quality metrics for the telecom pipeline.
    Thread-safe implementation for concurrent access.
    """
    
    def __init__(self, component_name: str, export_interval: int = 60):
        """
        Initialize metrics tracker.
        
        Args:
            component_name: Name of the pipeline component (generator, mediation, rating, billing)
            export_interval: Interval in seconds to export metrics
        """
        self.component_name = component_name
        self.export_interval = export_interval
        self._lock = threading.Lock()
        self._reset_metrics()
        
    def _reset_metrics(self):
        """Reset all metrics to initial state"""
        self.metrics = {
            "component": self.component_name,
            "start_time": datetime.utcnow().isoformat(),
            "last_updated": None,
            
            # Counters
            "records_processed": 0,
            "records_valid": 0,
            "records_invalid": 0,
            "records_duplicates": 0,
            
            # By record type
            "by_record_type": defaultdict(lambda: {
                "count": 0,
                "valid": 0,
                "invalid": 0
            }),
            
            # Error tracking
            "errors": defaultdict(int),
            "error_samples": [],
            
            # Latency tracking (in milliseconds)
            "latency": {
                "min": float('inf'),
                "max": 0,
                "sum": 0,
                "count": 0
            },
            
            # Throughput
            "throughput": {
                "records_per_second": 0,
                "window_start": datetime.utcnow().isoformat(),
                "window_count": 0
            }
        }
    
    def increment_processed(self, record_type: Optional[str] = None):
        """Increment processed records counter"""
        with self._lock:
            self.metrics["records_processed"] += 1
            self.metrics["throughput"]["window_count"] += 1
            if record_type:
                self.metrics["by_record_type"][record_type]["count"] += 1
            self._update_timestamp()
    
    def increment_valid(self, record_type: Optional[str] = None):
        """Increment valid records counter"""
        with self._lock:
            self.metrics["records_valid"] += 1
            if record_type:
                self.metrics["by_record_type"][record_type]["valid"] += 1
            self._update_timestamp()
    
    def increment_invalid(self, record_type: Optional[str] = None, error_type: Optional[str] = None):
        """Increment invalid records counter"""
        with self._lock:
            self.metrics["records_invalid"] += 1
            if record_type:
                self.metrics["by_record_type"][record_type]["invalid"] += 1
            if error_type:
                self.metrics["errors"][error_type] += 1
            self._update_timestamp()
    
    def increment_duplicates(self):
        """Increment duplicate records counter"""
        with self._lock:
            self.metrics["records_duplicates"] += 1
            self._update_timestamp()
    
    def record_error(self, error_type: str, error_message: str, sample_data: Optional[Dict] = None):
        """
        Record an error occurrence.
        
        Args:
            error_type: Category of error
            error_message: Error description
            sample_data: Optional sample of the problematic data
        """
        with self._lock:
            self.metrics["errors"][error_type] += 1
            
            # Keep max 100 error samples
            if len(self.metrics["error_samples"]) < 100:
                self.metrics["error_samples"].append({
                    "timestamp": datetime.utcnow().isoformat(),
                    "type": error_type,
                    "message": error_message,
                    "sample": sample_data
                })
            self._update_timestamp()
    
    def record_latency(self, latency_ms: float):
        """
        Record processing latency.
        
        Args:
            latency_ms: Processing time in milliseconds
        """
        with self._lock:
            lat = self.metrics["latency"]
            lat["min"] = min(lat["min"], latency_ms)
            lat["max"] = max(lat["max"], latency_ms)
            lat["sum"] += latency_ms
            lat["count"] += 1
            self._update_timestamp()
    
    def _update_timestamp(self):
        """Update last_updated timestamp"""
        self.metrics["last_updated"] = datetime.utcnow().isoformat()
    
    def calculate_throughput(self) -> float:
        """Calculate records per second"""
        with self._lock:
            window_start = datetime.fromisoformat(self.metrics["throughput"]["window_start"])
            elapsed = (datetime.utcnow() - window_start).total_seconds()
            
            if elapsed > 0:
                rps = self.metrics["throughput"]["window_count"] / elapsed
                self.metrics["throughput"]["records_per_second"] = round(rps, 2)
                return rps
            return 0.0
    
    def get_error_rate(self) -> float:
        """Calculate error rate as percentage"""
        with self._lock:
            total = self.metrics["records_processed"]
            if total > 0:
                return round((self.metrics["records_invalid"] / total) * 100, 2)
            return 0.0
    
    def get_duplicate_rate(self) -> float:
        """Calculate duplicate rate as percentage"""
        with self._lock:
            total = self.metrics["records_processed"]
            if total > 0:
                return round((self.metrics["records_duplicates"] / total) * 100, 2)
            return 0.0
    
    def get_average_latency(self) -> float:
        """Calculate average latency in milliseconds"""
        with self._lock:
            lat = self.metrics["latency"]
            if lat["count"] > 0:
                return round(lat["sum"] / lat["count"], 2)
            return 0.0
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary of all metrics"""
        with self._lock:
            self.calculate_throughput()
            
            return {
                "component": self.metrics["component"],
                "start_time": self.metrics["start_time"],
                "last_updated": self.metrics["last_updated"],
                "records": {
                    "processed": self.metrics["records_processed"],
                    "valid": self.metrics["records_valid"],
                    "invalid": self.metrics["records_invalid"],
                    "duplicates": self.metrics["records_duplicates"]
                },
                "rates": {
                    "error_rate_pct": self.get_error_rate(),
                    "duplicate_rate_pct": self.get_duplicate_rate(),
                    "throughput_rps": self.metrics["throughput"]["records_per_second"]
                },
                "latency_ms": {
                    "min": self.metrics["latency"]["min"] if self.metrics["latency"]["min"] != float('inf') else 0,
                    "max": self.metrics["latency"]["max"],
                    "avg": self.get_average_latency()
                },
                "by_record_type": dict(self.metrics["by_record_type"]),
                "top_errors": dict(sorted(
                    self.metrics["errors"].items(),
                    key=lambda x: x[1],
                    reverse=True
                )[:10])
            }
    
    def export_to_json(self, filepath: str):
        """Export metrics to JSON file"""
        try:
            summary = self.get_summary()
            with open(filepath, 'w') as f:
                json.dump(summary, f, indent=2, default=str)
            logger.info(f"Metrics exported to {filepath}")
        except Exception as e:
            logger.error(f"Failed to export metrics: {e}")
    
    def log_summary(self):
        """Log metrics summary"""
        summary = self.get_summary()
        logger.info(f"""
╔══════════════════════════════════════════════════════════════╗
║                    DATA QUALITY METRICS                       ║
╠══════════════════════════════════════════════════════════════╣
║ Component: {summary['component']:<48} ║
║ Records Processed: {summary['records']['processed']:<40} ║
║ Valid: {summary['records']['valid']:<52} ║
║ Invalid: {summary['records']['invalid']:<50} ║
║ Duplicates: {summary['records']['duplicates']:<47} ║
╠══════════════════════════════════════════════════════════════╣
║ Error Rate: {summary['rates']['error_rate_pct']:.2f}%{' '*46} ║
║ Duplicate Rate: {summary['rates']['duplicate_rate_pct']:.2f}%{' '*42} ║
║ Throughput: {summary['rates']['throughput_rps']:.2f} records/sec{' '*35} ║
║ Avg Latency: {summary['latency_ms']['avg']:.2f} ms{' '*43} ║
╚══════════════════════════════════════════════════════════════╝
        """)


class MetricsCollector:
    """
    Singleton metrics collector for the entire pipeline.
    Aggregates metrics from all components.
    """
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self.components: Dict[str, DataQualityMetrics] = {}
        self._initialized = True
    
    def register_component(self, name: str) -> DataQualityMetrics:
        """Register a new component and return its metrics tracker"""
        if name not in self.components:
            self.components[name] = DataQualityMetrics(name)
        return self.components[name]
    
    def get_component(self, name: str) -> Optional[DataQualityMetrics]:
        """Get metrics tracker for a component"""
        return self.components.get(name)
    
    def get_all_summaries(self) -> Dict[str, Any]:
        """Get summaries from all components"""
        return {
            name: metrics.get_summary()
            for name, metrics in self.components.items()
        }
    
    def export_all(self, directory: str):
        """Export all component metrics to files"""
        os.makedirs(directory, exist_ok=True)
        
        for name, metrics in self.components.items():
            filepath = os.path.join(directory, f"{name}_metrics.json")
            metrics.export_to_json(filepath)
        
        # Also export aggregated summary
        summary_path = os.path.join(directory, "pipeline_metrics.json")
        with open(summary_path, 'w') as f:
            json.dump(self.get_all_summaries(), f, indent=2, default=str)


# Global metrics collector instance
metrics_collector = MetricsCollector()


def get_metrics(component_name: str) -> DataQualityMetrics:
    """
    Get or create metrics tracker for a component.
    
    Usage:
        from utils.metrics import get_metrics
        metrics = get_metrics("mediation")
        metrics.increment_processed("voice")
        metrics.increment_valid("voice")
    """
    return metrics_collector.register_component(component_name)
