"""
Unit Tests for Data Generator
"""
import unittest
from unittest.mock import patch, MagicMock
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestGeneratorFunctions(unittest.TestCase):
    """Test cases for generator utility functions"""

    def setUp(self):
        """Set up test fixtures"""
        # Mock environment variables
        self.env_patcher = patch.dict(os.environ, {
            'KAFKA_BROKERS': 'localhost:9092',
            'POSTGRES_HOST': 'localhost',
            'POSTGRES_PORT': '5432',
            'POSTGRES_DB': 'test_db',
            'POSTGRES_USER': 'test_user',
            'POSTGRES_PASSWORD': 'test_pass'
        })
        self.env_patcher.start()

    def tearDown(self):
        """Tear down test fixtures"""
        self.env_patcher.stop()

    def test_generate_record_id_voice(self):
        """Test record ID generation for voice records"""
        from generateur_donnees import generate_record_id
        record_id = generate_record_id("voice")
        self.assertTrue(record_id.startswith("voice_"))
        parts = record_id.split("_")
        self.assertEqual(len(parts), 3)

    def test_generate_record_id_sms(self):
        """Test record ID generation for SMS records"""
        from generateur_donnees import generate_record_id
        record_id = generate_record_id("sms")
        self.assertTrue(record_id.startswith("sms_"))

    def test_generate_record_id_data(self):
        """Test record ID generation for data records"""
        from generateur_donnees import generate_record_id
        record_id = generate_record_id("data")
        self.assertTrue(record_id.startswith("data_"))

    def test_generate_cell_id_format(self):
        """Test cell ID format"""
        from generateur_donnees import generate_cell_id
        cell_id = generate_cell_id()
        self.assertIn("_", cell_id)
        city, number = cell_id.rsplit("_", 1)
        self.assertTrue(number.isdigit())
        self.assertIn(city, ["ALHOCEIMA", "IMZOUREN", "CASABLANCA", "RABAT", "TANGER"])

    def test_generate_technology_valid(self):
        """Test technology generation returns valid value"""
        from generateur_donnees import generate_technology
        valid_techs = ["2G", "3G", "4G", "5G"]
        for _ in range(100):
            tech = generate_technology()
            self.assertIn(tech, valid_techs)

    def test_generate_voice_cdr_structure(self):
        """Test voice CDR has required fields"""
        from generateur_donnees import generate_voice_cdr, get_timestamp_iso
        timestamp = get_timestamp_iso()
        cdr = generate_voice_cdr(timestamp)
        
        required_fields = ["record_type", "timestamp", "caller_id", "callee_id", 
                         "duration_sec", "cell_id", "technology"]
        for field in required_fields:
            self.assertIn(field, cdr)
        
        self.assertEqual(cdr["record_type"], "voice")
        self.assertIsInstance(cdr["duration_sec"], int)
        self.assertGreater(cdr["duration_sec"], 0)

    def test_generate_sms_cdr_structure(self):
        """Test SMS CDR has required fields"""
        from generateur_donnees import generate_sms_cdr, get_timestamp_iso
        timestamp = get_timestamp_iso()
        cdr = generate_sms_cdr(timestamp)
        
        required_fields = ["record_type", "timestamp", "sender_id", "receiver_id",
                         "cell_id", "technology"]
        for field in required_fields:
            self.assertIn(field, cdr)
        
        self.assertEqual(cdr["record_type"], "sms")

    def test_generate_data_edr_structure(self):
        """Test data EDR has required fields"""
        from generateur_donnees import generate_data_edr, get_timestamp_iso
        timestamp = get_timestamp_iso()
        edr = generate_data_edr(timestamp)
        
        required_fields = ["record_type", "timestamp", "user_id", "data_volume_mb",
                         "session_duration_sec", "cell_id", "technology"]
        for field in required_fields:
            self.assertIn(field, edr)
        
        self.assertEqual(edr["record_type"], "data")
        self.assertIsInstance(edr["data_volume_mb"], float)
        self.assertGreater(edr["data_volume_mb"], 0)

    def test_timestamp_iso_format(self):
        """Test timestamp is in ISO format"""
        from generateur_donnees import get_timestamp_iso
        from datetime import datetime
        
        timestamp = get_timestamp_iso()
        # Should not raise exception
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        self.assertIsNotNone(parsed)

    def test_distribution_sum(self):
        """Test that distribution values sum to 1"""
        from generateur_donnees import DIST_VOICE, DIST_SMS, DIST_DATA
        total = DIST_VOICE + DIST_SMS + DIST_DATA
        self.assertAlmostEqual(total, 1.0, places=2)


class TestAnomalyInjection(unittest.TestCase):
    """Test cases for anomaly injection"""

    @patch('generateur_donnees.ERROR_RATIO', 1.0)  # Always inject errors
    def test_anomaly_injection_modifies_record(self):
        """Test that anomaly injection can modify records"""
        from generateur_donnees import introduce_anomalies, generate_voice_cdr, get_timestamp_iso
        
        # Run multiple times to catch different anomaly types
        anomalies_found = False
        for _ in range(50):
            timestamp = get_timestamp_iso()
            original = generate_voice_cdr(timestamp)
            modified = introduce_anomalies(original.copy())
            
            # Check if any field was modified
            if original != modified:
                anomalies_found = True
                break
        
        # With 100% error ratio, we should find anomalies
        self.assertTrue(anomalies_found)


class TestPhoneNumberGeneration(unittest.TestCase):
    """Test cases for phone number generation"""

    def test_phone_number_format(self):
        """Test phone number starts with correct prefix"""
        from generateur_donnees import generate_phone_number
        
        phone = generate_phone_number()
        self.assertTrue(phone.startswith("2126"))
        self.assertEqual(len(phone), 12)


if __name__ == '__main__':
    unittest.main()
