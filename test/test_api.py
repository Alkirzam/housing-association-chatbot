import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pytest
from app import create_app  

@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client

def test_api_chat_response(client):
    res = client.post("/api/chat", json={"user_id": "TNT001", "message": "How to report an issue?"})
    assert res.status_code == 200, f"Expected status code 200 but got {res.status_code}"
    data = res.get_json()
    # Ensure 'response' key is available in the response
    assert "response" in data, f"Expected key 'response' in response. Available keys: {list(data.keys())}"
    # The expected response now is the language options prompt since the chatbot is in the language selection state.
    expected_text = "Please select your preferred language:"
    assert expected_text.lower() in data["response"].lower(), f"Expected '{expected_text}' in the response, but got: {data['response']}"
