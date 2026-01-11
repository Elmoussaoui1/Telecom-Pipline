"""
Unit Tests for Utility Modules
"""
import unittest
from datetime import datetime


class TestValidators(unittest.TestCase):
    """Test cases for validation utilities"""

    def test_validate_phone_number_valid(self):
        """Test valid phone number"""
        from utils.validators import validate_phone_number
        
        is_valid, error = validate_phone_number("212612345678")
        self.assertTrue(is_valid)
        self.assertIsNone(error)

    def test_validate_phone_number_invalid_format(self):
        """Test invalid phone number format"""
        from utils.validators import validate_phone_number
        
        is_valid, error = validate_phone_number("123456789")
        self.assertFalse(is_valid)
        self.assertIsNotNone(error)

    def test_validate_phone_number_empty(self):
        """Test empty phone number"""
        from utils.validators import validate_phone_number
        
        is_valid, error = validate_phone_number("")
        self.assertFalse(is_valid)

    def test_validate_timestamp_valid_iso(self):
        """Test valid ISO timestamp"""
        from utils.validators import validate_timestamp
        
        is_valid, error, parsed = validate_timestamp("2025-01-11T10:30:00+00:00")
        self.assertTrue(is_valid)
        self.assertIsNone(error)
        self.assertIsInstance(parsed, datetime)

    def test_validate_timestamp_with_z(self):
        """Test timestamp with Z suffix"""
        from utils.validators import validate_timestamp
        
        is_valid, error, parsed = validate_timestamp("2025-01-11T10:30:00Z")
        self.assertTrue(is_valid)
        self.assertIsInstance(parsed, datetime)

    def test_validate_timestamp_invalid(self):
        """Test invalid timestamp"""
        from utils.validators import validate_timestamp
        
        is_valid, error, parsed = validate_timestamp("not-a-timestamp")
        self.assertFalse(is_valid)
        self.assertIsNotNone(error)
        self.assertIsNone(parsed)

    def test_validate_record_type_voice(self):
        """Test valid record type: voice"""
        from utils.validators import validate_record_type
        
        is_valid, error = validate_record_type("voice")
        self.assertTrue(is_valid)

    def test_validate_record_type_invalid(self):
        """Test invalid record type"""
        from utils.validators import validate_record_type
        
        is_valid, error = validate_record_type("fax")
        self.assertFalse(is_valid)

    def test_validate_technology_4g(self):
        """Test valid technology: 4G"""
        from utils.validators import validate_technology
        
        is_valid, error = validate_technology("4G")
        self.assertTrue(is_valid)

    def test_validate_technology_lte(self):
        """Test valid technology: LTE"""
        from utils.validators import validate_technology
        
        is_valid, error = validate_technology("LTE")
        self.assertTrue(is_valid)

    def test_validate_positive_number_valid(self):
        """Test valid positive number"""
        from utils.validators import validate_positive_number
        
        is_valid, error = validate_positive_number(100, "duration")
        self.assertTrue(is_valid)

    def test_validate_positive_number_negative(self):
        """Test negative number"""
        from utils.validators import validate_positive_number
        
        is_valid, error = validate_positive_number(-50, "duration")
        self.assertFalse(is_valid)

    def test_validate_positive_number_zero(self):
        """Test zero is valid"""
        from utils.validators import validate_positive_number
        
        is_valid, error = validate_positive_number(0, "duration")
        self.assertTrue(is_valid)


class TestDataQualityMetrics(unittest.TestCase):
    """Test cases for data quality metrics"""

    def setUp(self):
        """Set up test metrics"""
        from utils.metrics import DataQualityMetrics
        self.metrics = DataQualityMetrics("test_component")

    def test_increment_processed(self):
        """Test incrementing processed counter"""
        self.metrics.increment_processed("voice")
        self.assertEqual(self.metrics.metrics["records_processed"], 1)

    def test_increment_valid(self):
        """Test incrementing valid counter"""
        self.metrics.increment_valid("voice")
        self.assertEqual(self.metrics.metrics["records_valid"], 1)

    def test_increment_invalid(self):
        """Test incrementing invalid counter"""
        self.metrics.increment_invalid("voice", "missing_field")
        self.assertEqual(self.metrics.metrics["records_invalid"], 1)
        self.assertEqual(self.metrics.metrics["errors"]["missing_field"], 1)

    def test_increment_duplicates(self):
        """Test incrementing duplicate counter"""
        self.metrics.increment_duplicates()
        self.assertEqual(self.metrics.metrics["records_duplicates"], 1)

    def test_error_rate_calculation(self):
        """Test error rate calculation"""
        for _ in range(10):
            self.metrics.increment_processed()
        for _ in range(2):
            self.metrics.increment_invalid()
        
        error_rate = self.metrics.get_error_rate()
        self.assertAlmostEqual(error_rate, 20.0, places=1)

    def test_error_rate_zero_records(self):
        """Test error rate with zero records"""
        error_rate = self.metrics.get_error_rate()
        self.assertEqual(error_rate, 0.0)

    def test_latency_recording(self):
        """Test latency recording"""
        self.metrics.record_latency(10.5)
        self.metrics.record_latency(20.0)
        self.metrics.record_latency(15.5)
        
        avg = self.metrics.get_average_latency()
        self.assertAlmostEqual(avg, 15.33, places=1)

    def test_summary_structure(self):
        """Test summary has expected structure"""
        self.metrics.increment_processed("voice")
        self.metrics.increment_valid("voice")
        
        summary = self.metrics.get_summary()
        
        self.assertIn("component", summary)
        self.assertIn("records", summary)
        self.assertIn("rates", summary)
        self.assertIn("latency_ms", summary)

    def test_by_record_type_tracking(self):
        """Test tracking by record type"""
        self.metrics.increment_processed("voice")
        self.metrics.increment_processed("voice")
        self.metrics.increment_processed("sms")
        
        summary = self.metrics.get_summary()
        
        self.assertEqual(summary["by_record_type"]["voice"]["count"], 2)
        self.assertEqual(summary["by_record_type"]["sms"]["count"], 1)


class TestMetricsCollector(unittest.TestCase):
    """Test cases for metrics collector singleton"""

    def test_singleton_instance(self):
        """Test that MetricsCollector is singleton"""
        from utils.metrics import MetricsCollector
        
        collector1 = MetricsCollector()
        collector2 = MetricsCollector()
        
        self.assertIs(collector1, collector2)

    def test_register_component(self):
        """Test registering a component"""
        from utils.metrics import MetricsCollector, DataQualityMetrics
        
        collector = MetricsCollector()
        metrics = collector.register_component("test_component_2")
        
        self.assertIsInstance(metrics, DataQualityMetrics)

    def test_get_component(self):
        """Test getting a registered component"""
        from utils.metrics import MetricsCollector
        
        collector = MetricsCollector()
        collector.register_component("test_component_3")
        
        metrics = collector.get_component("test_component_3")
        self.assertIsNotNone(metrics)

    def test_get_nonexistent_component(self):
        """Test getting a non-existent component"""
        from utils.metrics import MetricsCollector
        
        collector = MetricsCollector()
        metrics = collector.get_component("nonexistent")
        
        self.assertIsNone(metrics)


if __name__ == '__main__':
    unittest.main()
