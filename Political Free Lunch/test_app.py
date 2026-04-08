import pytest
from app import _is_stop

def test_is_stop_empty_inputs():
    assert _is_stop(None) is False
    assert _is_stop("") is False
    assert _is_stop("   ") is False

def test_is_stop_valid_keywords():
    # Base keywords
    for word in ("stop", "stop.", "stop!", "unsubscribe", "quit", "cancel", "end"):
        assert _is_stop(word) is True

def test_is_stop_capitalization():
    assert _is_stop("STOP") is True
    assert _is_stop("Quit") is True
    assert _is_stop("Unsubscribe") is True
    assert _is_stop("StOp!") is True

def test_is_stop_whitespace():
    assert _is_stop(" stop ") is True
    assert _is_stop("   cancel   ") is True
    assert _is_stop("\tquit\n") is True

def test_is_stop_invalid_inputs():
    assert _is_stop("stop please") is False
    assert _is_stop("don't stop") is False
    assert _is_stop("hello") is False
    assert _is_stop("stopper") is False
    assert _is_stop("quitter") is False
