import pytest
from unittest.mock import patch
from classifier import _score_conversation

def test_score_conversation_empty():
    assert _score_conversation([]) == 0

@patch('classifier._score_message')
def test_score_conversation_no_keywords(mock_score_message):
    mock_score_message.return_value = 0
    messages = [
        {"body": "Hey, how are you?"},
        {"body": "I am fine, thanks!"}
    ]
    assert _score_conversation(messages) == 0
    assert mock_score_message.call_count == 2

@patch('classifier._score_message')
def test_score_conversation_mixed(mock_score_message):
    # Setup mock to return specific scores based on the call order
    mock_score_message.side_effect = [0, 2, 0, 3]
    messages = [
        {"body": "Hello there"},
        {"body": "Please vote in the election"},
        {"body": "Just checking in"},
        {"body": "Support actblue"}
    ]
    assert _score_conversation(messages) == 5
    assert mock_score_message.call_count == 4

@patch('classifier._score_message')
def test_score_conversation_none_body(mock_score_message):
    mock_score_message.side_effect = [0, 0, 1]
    messages = [
        {"body": None},
        {"body": ""},
        {"body": "vote"}
    ]
    assert _score_conversation(messages) == 1
    assert mock_score_message.call_count == 3
