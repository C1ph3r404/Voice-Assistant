import json
import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch

from app.main import app
from app.models.schemas import ChatMessage

@pytest.fixture
def client():
    return TestClient(app)

def test_root_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert "live_call" in data["endpoints"]

def test_health_endpoint(client):
    with patch("app.services.ollama_service.ollama_service.check_health", new_callable=AsyncMock) as mock_health:
        mock_health.return_value = (True, True)
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["ollama_connected"] is True
        assert data["target_model_available"] is True

def test_chat_non_streaming(client):
    with patch("app.services.ollama_service.ollama_service.chat", new_callable=AsyncMock) as mock_chat:
        mock_chat.return_value = ("Hello! How can I help you?", "User said hello.", 120.5)
        
        payload = {
            "messages": [{"role": "user", "content": "Hi there"}]
        }
        response = client.post("/api/chat", json=payload)
        assert response.status_code == 200
        data = response.json()
        assert data["message"]["content"] == "Hello! How can I help you?"
        assert data["thought"] == "User said hello."
        assert data["done"] is True

def test_chat_streaming(client):
    async def mock_stream_chat(*args, **kwargs):
        yield "Hello", "", False
        yield " world!", "", False
        yield "", "", True

    with patch("app.services.ollama_service.ollama_service.stream_chat", side_effect=mock_stream_chat):
        payload = {
            "messages": [{"role": "user", "content": "Hello"}]
        }
        response = client.post("/api/chat/stream", json=payload)
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]
        text = response.text
        assert '{"type": "token", "content": "Hello"}' in text
        assert '{"type": "token", "content": " world!"}' in text
        assert '{"type": "done"' in text

def test_websocket_live_call_flow(client):
    async def mock_stream_chat(*args, **kwargs):
        yield "Hello there! ", "thinking...", False
        yield "How can I help you today?", "", False
        yield "", "", True

    with patch("app.services.ollama_service.ollama_service.stream_chat", side_effect=mock_stream_chat):
        with client.websocket_connect("/ws/call?session_id=test-call-123") as ws:
            # 1. Server sends call_connected
            init_msg = ws.receive_json()
            assert init_msg["type"] == "call_connected"
            assert init_msg["session_id"] == "test-call-123"

            # 2. Ping / Pong
            ws.send_json({"type": "ping"})
            pong_msg = ws.receive_json()
            assert pong_msg["type"] == "pong"

            # 3. User speech
            ws.send_json({"type": "user_speech", "text": "Hello"})
            
            # Receive events from turn
            events = []
            while True:
                msg = ws.receive_json()
                events.append(msg)
                if msg["type"] == "assistant_done":
                    break

            types = [e["type"] for e in events]
            assert "assistant_token" in types
            assert "assistant_sentence" in types
            assert "assistant_done" in types

            # 4. Interruption event
            ws.send_json({"type": "interrupt"})
            intr_msg = ws.receive_json()
            assert intr_msg["type"] == "interrupted"

            # 5. End call
            ws.send_json({"type": "end_call"})
            end_msg = ws.receive_json()
            assert end_msg["type"] == "call_ended"
