import pytest
from app import _extract_sender_name

def test_extract_sender_name_texts_from():
    # Matches: r'unsubscribed from texts from (.+?)(?:\s+and will|\s+BID|\.|\s*$)'
    assert _extract_sender_name("unsubscribed from texts from Bernie Sanders and will") == "Bernie Sanders"
    assert _extract_sender_name("Unsubscribed from texts from Joe Biden BID") == "Joe Biden"
    assert _extract_sender_name("unsubscribed from texts from Donald Trump.") == "Donald Trump"
    assert _extract_sender_name("unsubscribed from texts from PAC") == "PAC"
    assert _extract_sender_name("UNSUBSCRIBED FROM TEXTS FROM CAMPAIGN") == "CAMPAIGN"

def test_extract_sender_name_from():
    # Matches: r'unsubscribed from (.+?)(?:\s+BID|\s+and will|\.|\s*$)'
    assert _extract_sender_name("unsubscribed from Bernie Sanders and will") == "Bernie Sanders"
    assert _extract_sender_name("unsubscribed from Joe Biden BID") == "Joe Biden"
    assert _extract_sender_name("unsubscribed from Donald Trump.") == "Donald Trump"
    assert _extract_sender_name("unsubscribed from PAC") == "PAC"
    assert _extract_sender_name("UNSUBSCRIBED FROM CAMPAIGN") == "CAMPAIGN"

def test_extract_sender_name_paid_for_by():
    # Matches: r'paid for by (.+?)(?:\.|,|\s*$)'
    assert _extract_sender_name("paid for by Bernie Sanders.") == "Bernie Sanders"
    assert _extract_sender_name("paid for by Joe Biden,") == "Joe Biden"
    assert _extract_sender_name("paid for by Donald Trump") == "Donald Trump"
    assert _extract_sender_name("PAID FOR BY PAC") == "PAC"

def test_extract_sender_name_none_or_empty():
    assert _extract_sender_name(None) is None
    assert _extract_sender_name("") is None

def test_extract_sender_name_no_match():
    assert _extract_sender_name("this is just a random text") is None
    assert _extract_sender_name("stop") is None
