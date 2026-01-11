"""
Unit Tests for Mediation Engine
"""
import unittest
from unittest.mock import patch, MagicMock
import sys
import os
import json

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestValidationRules(unittest.TestCase):
    """Test cases for validation rules"""

    def setUp(self):
        """Set up test fixtures"""
        self.valid_voice_record = {
            "record_type": "voice",
            "timestamp": "2025-01-11T10:30:00+00:00",
            "caller_id": "212610000001",
            "callee_id": "212610000002",
            "duration_sec": 120,
            "cell_id": "CASABLANCA_15",
            "technology": "4G"
        }
        
        self.valid_sms_record = {
            "record_type": "sms",
            "timestamp": "2025-01-11T10:30:00+00:00",
            "sender_id": "212610000001",
            "receiver_id": "212610000002",
            "cell_id": "RABAT_10",
            "technology": "3G"
        }
        
        self.valid_data_record = {
            "record_type": "data",
            "timestamp": "2025-01-11T10:30:00+00:00",
            "user_id": "212610000001",
            "data_volume_mb": 150.5,
            "session_duration_sec": 3600,
            "cell_id": "TANGER_5",
            "technology": "5G"
        }

    def test_valid_voice_record_passes(self):
        """Test that valid voice record passes validation"""
        from mediation_engine import validate_and_normalize
        clean, errors = validate_and_normalize(self.valid_voice_record)
        
        self.assertIsNotNone(clean)
        self.assertIsNone(errors)
        self.assertEqual(clean["record_type"], "voice")
        self.assertEqual(clean["caller_id"], "212610000001")

    def test_valid_sms_record_passes(self):
        """Test that valid SMS record passes validation"""
        from mediation_engine import validate_and_normalize
        clean, errors = validate_and_normalize(self.valid_sms_record)
        
        self.assertIsNotNone(clean)
        self.assertIsNone(errors)
        self.assertEqual(clean["record_type"], "sms")

    def test_valid_data_record_passes(self):
        """Test that valid data record passes validation"""
        from mediation_engine import validate_and_normalize
        clean, errors = validate_and_normalize(self.valid_data_record)
        
        self.assertIsNotNone(clean)
        self.assertIsNone(errors)
        self.assertEqual(clean["record_type"], "data")

    def test_invalid_record_type_fails(self):
        """Test that invalid record type fails validation"""
        from mediation_engine import validate_and_normalize
        
        invalid_record = self.valid_voice_record.copy()
        invalid_record["record_type"] = "fax"
        
        clean, errors = validate_and_normalize(invalid_record)
        
        self.assertIsNone(clean)
        self.assertIsNotNone(errors)
        self.assertTrue(any("R1" in e for e in errors))

    def test_missing_timestamp_fails(self):
        """Test that missing timestamp fails validation"""
        from mediation_engine import validate_and_normalize
        
        invalid_record = self.valid_voice_record.copy()
        del invalid_record["timestamp"]
        
        clean, errors = validate_and_normalize(invalid_record)
        
        self.assertIsNone(clean)
        self.assertIsNotNone(errors)
        self.assertTrue(any("R2" in e for e in errors))

    def test_invalid_timestamp_format_fails(self):
        """Test that invalid timestamp format fails validation"""
        from mediation_engine import validate_and_normalize
        
        invalid_record = self.valid_voice_record.copy()
        invalid_record["timestamp"] = "not-a-timestamp"
        
        clean, errors = validate_and_normalize(invalid_record)
        
        self.assertIsNone(clean)
        self.assertIsNotNone(errors)
        self.assertTrue(any("R2" in e for e in errors))

    def test_invalid_technology_fails(self):
        """Test that invalid technology fails validation"""
        from mediation_engine import validate_and_normalize
        
        invalid_record = self.valid_voice_record.copy()
        invalid_record["technology"] = "6G"
        
        clean, errors = validate_and_normalize(invalid_record)
        
        self.assertIsNone(clean)
        self.assertIsNotNone(errors)
        self.assertTrue(any("R4" in e for e in errors))

    def test_voice_missing_caller_id_fails(self):
        """Test that voice record without caller_id fails"""
        from mediation_engine import validate_and_normalize
        
        invalid_record = self.valid_voice_record.copy()
        del invalid_record["caller_id"]
        
        clean, errors = validate_and_normalize(invalid_record)
        
        self.assertIsNone(clean)
        self.assertIsNotNone(errors)
        self.assertTrue(any("R3_voice" in e for e in errors))

    def test_voice_negative_duration_fails(self):
        """Test that voice record with negative duration fails"""
        from mediation_engine import validate_and_normalize
        
        invalid_record = self.valid_voice_record.copy()
        invalid_record["duration_sec"] = -100
        
        clean, errors = validate_and_normalize(invalid_record)
        
        self.assertIsNone(clean)
        self.assertIsNotNone(errors)
        self.assertTrue(any("R3_voice" in e for e in errors))

    def test_sms_missing_sender_id_fails(self):
        """Test that SMS record without sender_id fails"""
        from mediation_engine import validate_and_normalize
        
        invalid_record = self.valid_sms_record.copy()
        del invalid_record["sender_id"]
        
        clean, errors = validate_and_normalize(invalid_record)
        
        self.assertIsNone(clean)
        self.assertIsNotNone(errors)
        self.assertTrue(any("R3_sms" in e for e in errors))

    def test_data_missing_user_id_fails(self):
        """Test that data record without user_id fails"""
        from mediation_engine import validate_and_normalize
        
        invalid_record = self.valid_data_record.copy()
        del invalid_record["user_id"]
        
        clean, errors = validate_and_normalize(invalid_record)
        
        self.assertIsNone(clean)
        self.assertIsNotNone(errors)
        self.assertTrue(any("R3_data" in e for e in errors))

    def test_data_negative_volume_fails(self):
        """Test that data record with negative volume fails"""
        from mediation_engine import validate_and_normalize
        
        invalid_record = self.valid_data_record.copy()
        invalid_record["data_volume_mb"] = -50.0
        
        clean, errors = validate_and_normalize(invalid_record)
        
        self.assertIsNone(clean)
        self.assertIsNotNone(errors)
        self.assertTrue(any("R3_data" in e for e in errors))

    def test_lte_technology_valid(self):
        """Test that LTE is a valid technology"""
        from mediation_engine import VALID_TECHNOLOGIES
        self.assertIn("LTE", VALID_TECHNOLOGIES)


class TestRecordNormalization(unittest.TestCase):
    """Test cases for record normalization"""

    def test_voice_normalization_fields(self):
        """Test that voice record is normalized correctly"""
        from mediation_engine import validate_and_normalize
        
        record = {
            "record_type": "voice",
            "timestamp": "2025-01-11T10:30:00+00:00",
            "caller_id": "212610000001",
            "callee_id": "212610000002",
            "duration_sec": 120,
            "cell_id": "CASABLANCA_15",
            "technology": "4G",
            "extra_field": "should_be_ignored"
        }
        
        clean, errors = validate_and_normalize(record)
        
        self.assertNotIn("extra_field", clean)
        self.assertIn("caller_id", clean)
        self.assertIn("callee_id", clean)
        self.assertIn("duration_sec", clean)

    def test_data_normalization_includes_session_duration(self):
        """Test that data normalization includes session duration"""
        from mediation_engine import validate_and_normalize
        
        record = {
            "record_type": "data",
            "timestamp": "2025-01-11T10:30:00+00:00",
            "user_id": "212610000001",
            "data_volume_mb": 150.5,
            "session_duration_sec": 3600,
            "cell_id": "TANGER_5",
            "technology": "5G"
        }
        
        clean, errors = validate_and_normalize(record)
        
        self.assertEqual(clean["session_duration_sec"], 3600)


class TestDeduplication(unittest.TestCase):
    """Test cases for deduplication logic"""

    def test_seen_ids_max_length(self):
        """Test that SEEN_IDS has correct max length"""
        from mediation_engine import SEEN_IDS
        self.assertEqual(SEEN_IDS.maxlen, 10000)


if __name__ == '__main__':
    unittest.main()
