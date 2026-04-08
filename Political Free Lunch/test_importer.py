import pytest
from unittest.mock import patch, MagicMock
import subprocess
import sqlite3

from importer import import_from_adb

@pytest.fixture
def db_mock():
    # Return a dummy mock connection
    conn = MagicMock(spec=sqlite3.Connection)
    return conn

@patch('subprocess.run')
def test_import_from_adb_devices_exception(mock_run, db_mock):
    # Test that FileNotFoundError when querying devices returns -1
    mock_run.side_effect = FileNotFoundError()
    assert import_from_adb(db_mock) == -1

    # Test that subprocess.TimeoutExpired when querying devices returns -1
    mock_run.side_effect = subprocess.TimeoutExpired(cmd="adb devices", timeout=5)
    assert import_from_adb(db_mock) == -1

@patch('subprocess.run')
def test_import_from_adb_devices_nonzero_return(mock_run, db_mock):
    # Test that a non-zero return code when querying devices returns -1
    mock_result = MagicMock()
    mock_result.returncode = 1
    mock_run.return_value = mock_result

    assert import_from_adb(db_mock) == -1

@patch('subprocess.run')
def test_import_from_adb_devices_no_authorized_device(mock_run, db_mock):
    # Test that zero return code, but no authorized devices returns -1
    mock_result = MagicMock()
    mock_result.returncode = 0
    # No devices listed
    mock_result.stdout = "List of devices attached\n"
    mock_run.return_value = mock_result

    assert import_from_adb(db_mock) == -1

    # Unauthorized device listed
    mock_result.stdout = "List of devices attached\n1234567890abcdef\tunauthorized\n"
    assert import_from_adb(db_mock) == -1

@patch('subprocess.run')
def test_import_from_adb_shell_exception(mock_run, db_mock):
    # Test exceptions in the second subprocess call (adb shell)

    def side_effect(*args, **kwargs):
        if "devices" in args[0]:
            mock_result = MagicMock()
            mock_result.returncode = 0
            mock_result.stdout = "List of devices attached\n1234567890abcdef\tdevice\n"
            return mock_result
        elif "shell" in args[0]:
            raise FileNotFoundError()

    mock_run.side_effect = side_effect

    assert import_from_adb(db_mock) == -1

    def side_effect_timeout(*args, **kwargs):
        if "devices" in args[0]:
            mock_result = MagicMock()
            mock_result.returncode = 0
            mock_result.stdout = "List of devices attached\n1234567890abcdef\tdevice\n"
            return mock_result
        elif "shell" in args[0]:
            raise subprocess.TimeoutExpired(cmd="adb shell content query", timeout=60)

    mock_run.side_effect = side_effect_timeout

    assert import_from_adb(db_mock) == -1

@patch('subprocess.run')
def test_import_from_adb_shell_nonzero_return(mock_run, db_mock):
    # Test non-zero return in the second subprocess call (adb shell)

    def side_effect(*args, **kwargs):
        if "devices" in args[0]:
            mock_result = MagicMock()
            mock_result.returncode = 0
            mock_result.stdout = "List of devices attached\n1234567890abcdef\tdevice\n"
            return mock_result
        elif "shell" in args[0]:
            mock_result = MagicMock()
            mock_result.returncode = 1
            return mock_result

    mock_run.side_effect = side_effect

    assert import_from_adb(db_mock) == -1
