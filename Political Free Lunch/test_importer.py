import pytest
from datetime import datetime, timezone
import sys
import os

# Add the project directory to the path so importer can be imported
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from importer import _epoch_ms_to_utc

def test_epoch_ms_to_utc_valid():
    # 1609459200000 ms is 2021-01-01 00:00:00 UTC
    expected = datetime(2021, 1, 1, 0, 0, 0, tzinfo=timezone.utc).isoformat()
    assert _epoch_ms_to_utc("1609459200000") == expected
    assert _epoch_ms_to_utc(1609459200000) == expected

def test_epoch_ms_to_utc_invalid(mocker):
    # Mock datetime.now to return a fixed time so we can assert the fallback value
    mock_now = datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc)

    # We patch only 'now' to keep 'fromtimestamp' working natively,
    # so it correctly raises ValueError/OSError for out-of-bounds timestamps.
    class MockDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return mock_now

    mocker.patch("importer.datetime", MockDatetime)

    expected_fallback = mock_now.isoformat()

    # Test ValueError (invalid string)
    assert _epoch_ms_to_utc("not_a_number") == expected_fallback

    # Test TypeError (None)
    assert _epoch_ms_to_utc(None) == expected_fallback

    # Test OSError/ValueError (Number out of range for timestamp on some platforms)
    # Using a very large number that will cause an exception in fromtimestamp
    assert _epoch_ms_to_utc(10**20) == expected_fallback
