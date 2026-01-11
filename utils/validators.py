"""
Validation Utilities for Telecom Pipeline
Common validation functions used across components
"""
import re
from datetime import datetime
from typing import Optional, Tuple, List, Any, Dict

# Valid values for validation
VALID_RECORD_TYPES = {"voice", "sms", "data"}
VALID_TECHNOLOGIES = {"2G", "3G", "4G", "5G", "LTE"}
VALID_REGIONS = {"Tanger", "Rabat", "Casablanca", "Fès", "Al Hoceima", "Oujda"}

# Phone number pattern (Moroccan format)
PHONE_PATTERN = re.compile(r'^2126\d{8}$')


def validate_phone_number(phone: str) -> Tuple[bool, Optional[str]]:
    """
    Validate a Moroccan phone number.
    
    Args:
        phone: Phone number to validate
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not phone:
        return False, "Phone number is required"
    
    if not isinstance(phone, str):
        return False, "Phone number must be a string"
    
    if not PHONE_PATTERN.match(phone):
        return False, f"Invalid phone number format: {phone}"
    
    return True, None


def validate_timestamp(timestamp: str) -> Tuple[bool, Optional[str], Optional[datetime]]:
    """
    Validate an ISO 8601 timestamp.
    
    Args:
        timestamp: Timestamp string to validate
        
    Returns:
        Tuple of (is_valid, error_message, parsed_datetime)
    """
    if not timestamp:
        return False, "Timestamp is required", None
    
    try:
        # Handle Z suffix
        ts = timestamp.replace("Z", "+00:00")
        parsed = datetime.fromisoformat(ts)
        return True, None, parsed
    except (ValueError, AttributeError) as e:
        return False, f"Invalid timestamp format: {e}", None


def validate_record_type(record_type: str) -> Tuple[bool, Optional[str]]:
    """
    Validate record type.
    
    Args:
        record_type: Type of record (voice, sms, data)
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not record_type:
        return False, "Record type is required"
    
    if record_type not in VALID_RECORD_TYPES:
        return False, f"Invalid record type: {record_type}. Must be one of {VALID_RECORD_TYPES}"
    
    return True, None


def validate_technology(technology: str) -> Tuple[bool, Optional[str]]:
    """
    Validate network technology.
    
    Args:
        technology: Network technology (2G, 3G, 4G, 5G, LTE)
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if technology and technology not in VALID_TECHNOLOGIES:
        return False, f"Invalid technology: {technology}. Must be one of {VALID_TECHNOLOGIES}"
    
    return True, None


def validate_positive_number(value: Any, field_name: str) -> Tuple[bool, Optional[str]]:
    """
    Validate that a value is a positive number.
    
    Args:
        value: Value to validate
        field_name: Name of the field for error messages
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if value is None:
        return False, f"{field_name} is required"
    
    if not isinstance(value, (int, float)):
        return False, f"{field_name} must be a number"
    
    if value < 0:
        return False, f"{field_name} must be non-negative"
    
    return True, None


def validate_voice_record(record: Dict) -> Tuple[bool, List[str]]:
    """
    Validate a voice CDR record.
    
    Args:
        record: Voice record dictionary
        
    Returns:
        Tuple of (is_valid, list of errors)
    """
    errors = []
    
    # Validate caller_id
    is_valid, error = validate_phone_number(record.get("caller_id"))
    if not is_valid and record.get("caller_id"):
        errors.append(f"caller_id: {error}")
    elif not record.get("caller_id"):
        errors.append("caller_id is required")
    
    # Validate callee_id
    is_valid, error = validate_phone_number(record.get("callee_id"))
    if not is_valid and record.get("callee_id"):
        errors.append(f"callee_id: {error}")
    elif not record.get("callee_id"):
        errors.append("callee_id is required")
    
    # Validate duration
    is_valid, error = validate_positive_number(record.get("duration_sec"), "duration_sec")
    if not is_valid:
        errors.append(error)
    
    return len(errors) == 0, errors


def validate_sms_record(record: Dict) -> Tuple[bool, List[str]]:
    """
    Validate an SMS CDR record.
    
    Args:
        record: SMS record dictionary
        
    Returns:
        Tuple of (is_valid, list of errors)
    """
    errors = []
    
    # Validate sender_id
    is_valid, error = validate_phone_number(record.get("sender_id"))
    if not is_valid and record.get("sender_id"):
        errors.append(f"sender_id: {error}")
    elif not record.get("sender_id"):
        errors.append("sender_id is required")
    
    # Validate receiver_id
    is_valid, error = validate_phone_number(record.get("receiver_id"))
    if not is_valid and record.get("receiver_id"):
        errors.append(f"receiver_id: {error}")
    elif not record.get("receiver_id"):
        errors.append("receiver_id is required")
    
    return len(errors) == 0, errors


def validate_data_record(record: Dict) -> Tuple[bool, List[str]]:
    """
    Validate a data EDR record.
    
    Args:
        record: Data record dictionary
        
    Returns:
        Tuple of (is_valid, list of errors)
    """
    errors = []
    
    # Validate user_id
    is_valid, error = validate_phone_number(record.get("user_id"))
    if not is_valid and record.get("user_id"):
        errors.append(f"user_id: {error}")
    elif not record.get("user_id"):
        errors.append("user_id is required")
    
    # Validate data_volume_mb
    is_valid, error = validate_positive_number(record.get("data_volume_mb"), "data_volume_mb")
    if not is_valid:
        errors.append(error)
    
    return len(errors) == 0, errors


def validate_record(record: Dict) -> Tuple[bool, List[str]]:
    """
    Validate any type of record.
    
    Args:
        record: Record dictionary with record_type field
        
    Returns:
        Tuple of (is_valid, list of errors)
    """
    errors = []
    
    # Validate common fields
    is_valid, error = validate_record_type(record.get("record_type"))
    if not is_valid:
        errors.append(error)
        return False, errors  # Can't continue without valid record type
    
    is_valid, error, _ = validate_timestamp(record.get("timestamp"))
    if not is_valid:
        errors.append(error)
    
    is_valid, error = validate_technology(record.get("technology"))
    if not is_valid:
        errors.append(error)
    
    # Validate type-specific fields
    record_type = record.get("record_type")
    
    if record_type == "voice":
        is_valid, type_errors = validate_voice_record(record)
        errors.extend(type_errors)
    elif record_type == "sms":
        is_valid, type_errors = validate_sms_record(record)
        errors.extend(type_errors)
    elif record_type == "data":
        is_valid, type_errors = validate_data_record(record)
        errors.extend(type_errors)
    
    return len(errors) == 0, errors
