import unittest
from unittest.mock import patch
from app.chatbot import Chatbot

@patch("app.chatbot.Chatbot.retrieve_context")
@patch("app.chatbot.Chatbot.generate_answer")
def test_chatbot_integration(mock_generate_answer, mock_retrieve_context):
    # Set up the mocks:
    # When Chatbot calls retrieve_context, return a dummy context.
    mock_retrieve_context.return_value = "Some plumbing context"
    # When Chatbot calls generate_answer, return a fixed answer.
    mock_generate_answer.return_value = "A plumber will be sent."

    chatbot = Chatbot()
    # Set the chatbot state so that it processes a question.
    # In this case, we set it to ASK_QUESTION which is appropriate for processing a user query.
    chatbot.current_state = "ASK_QUESTION"
    
    # Process a user query.
    result, options = chatbot.get_response("My kitchen is leaking")
    
    # Verify that the generated answer contains the word "plumber".
    assert "plumber" in result.lower(), f"Expected 'plumber' in the response, but got: {result}"

if __name__ == "__main__":
    unittest.main()
