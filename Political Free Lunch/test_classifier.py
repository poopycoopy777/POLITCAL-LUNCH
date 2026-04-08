import pytest
from classifier import _is_unsub_confirmation

def test_is_unsub_confirmation_none_or_empty():
    assert _is_unsub_confirmation(None) is False
    assert _is_unsub_confirmation("") is False

def test_is_unsub_confirmation_positive_matches():
    phrases = [
        "You are now unsubscribed.",
        "You have opted out of messages",
        "Successful opt-out from texts",
        "You've been removed from our list",
        "You will no longer receive texts",
        "You will not receive further messages",
        "You won't receive more texts",
        "Your number have been removed.",
        "You have successfully unsubscribed",
        "you have been unsubscribed from this list",
        "Your request has been accepted."
    ]
    for phrase in phrases:
        assert _is_unsub_confirmation(phrase) is True

def test_is_unsub_confirmation_case_insensitivity():
    assert _is_unsub_confirmation("UNSUBSCRIBED") is True
    assert _is_unsub_confirmation("OpTeD OuT") is True
    assert _is_unsub_confirmation("NO LONGER RECEIVE") is True

def test_is_unsub_confirmation_negative_matches():
    phrases = [
        "Please unsubscribe me",
        "I want to opt out",
        "Remove me from this list",
        "Stop sending me messages",
        "This is an unrelated message",
        "unsubscribing now...", # Wait, "unsubscribed" is the keyword, not "unsubscribing"
        "I will remove myself",
        "have been removing",
        "request is accepted" # instead of request has been accepted
    ]
    for phrase in phrases:
        assert _is_unsub_confirmation(phrase) is False

def test_is_unsub_confirmation_edge_cases():
    # Only whitespace
    assert _is_unsub_confirmation("   ") is False

    # Very long string without keyword
    assert _is_unsub_confirmation("a" * 1000) is False

    # Very long string with keyword
    assert _is_unsub_confirmation("a" * 500 + "unsubscribed" + "b" * 500) is True
