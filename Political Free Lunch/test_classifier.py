from unittest.mock import patch
from classifier import _score_conversation

def test_score_conversation_empty():
    assert _score_conversation([]) == 0

@patch('classifier._score_message')
def test_score_conversation_aggregation(mock_score_message):
    mock_score_message.side_effect = [3, 1, 0] # mock return values for 3 messages

    messages = [
        {"body": "Message 1"},
        {"body": "Message 2"},
        {"body": "Message 3"}
    ]

    total_score = _score_conversation(messages)

    assert total_score == 4
    assert mock_score_message.call_count == 3

    # Check that _score_message was called with the right arguments
    mock_score_message.assert_any_call("Message 1")
    mock_score_message.assert_any_call("Message 2")
    mock_score_message.assert_any_call("Message 3")

def test_score_conversation_missing_body():
    messages = [
        {"body": ""},
        {"body": None}
    ]
    assert _score_conversation(messages) == 0
