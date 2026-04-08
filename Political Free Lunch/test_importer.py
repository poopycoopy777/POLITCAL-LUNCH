import pytest
from importer import _normalize_address

def test_normalize_address_empty():
    assert _normalize_address(None) == ""
    assert _normalize_address("") == ""

def test_normalize_address_10_digits():
    # Should prepend +1
    assert _normalize_address("1234567890") == "+11234567890"
    assert _normalize_address("(123) 456-7890") == "+11234567890"
    assert _normalize_address("123.456.7890") == "+11234567890"

def test_normalize_address_11_digits_us():
    # Starts with 1, should prepend +
    assert _normalize_address("11234567890") == "+11234567890"
    assert _normalize_address("1 (123) 456-7890") == "+11234567890"

def test_normalize_address_already_prefixed():
    assert _normalize_address("+11234567890") == "+11234567890"
    assert _normalize_address("+441234567890") == "+441234567890"
    assert _normalize_address("+1 (123) 456-7890") == "+11234567890"

def test_normalize_address_short_number():
    # Digits less than 10 should remain as is
    assert _normalize_address("12345") == "12345"
    assert _normalize_address("911") == "911"

def test_normalize_address_international_no_prefix():
    # Length >= 10, not starting with + and not a 10 digit or 11 digit US number
    assert _normalize_address("44123456789") == "44123456789" # 11 digits, not starting with 1
    assert _normalize_address("441234567890") == "441234567890" # 12 digits
