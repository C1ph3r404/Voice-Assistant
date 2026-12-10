from typing import List, Literal, Optional, Dict, Any
from pydantic import BaseModel, Field
import time

class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str

class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    model: Optional[str] = None
    stream: bool = False
    system_prompt: Optional[str] = None
    temperature: Optional[float] = None

class ChatResponse(BaseModel):
    message: ChatMessage
    thought: Optional[str] = None
    model: str
    duration_ms: float
    done: bool = True

class ModelInfo(BaseModel):
    name: str
    size: Optional[int] = None
    modified_at: Optional[str] = None

class HealthResponse(BaseModel):
    status: str
    ollama_connected: bool
    target_model_available: bool
    model: str
    timestamp: float = Field(default_factory=time.time)

# WebSocket Live Call Protocol Schemas
class CallClientMessage(BaseModel):
    """Message sent from Android app to backend server during a live call."""
    type: Literal["user_speech", "interrupt", "ping", "end_call", "configure"]
    text: Optional[str] = None
    is_final: Optional[bool] = True
    session_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

class CallServerMessage(BaseModel):
    """Message sent from backend server to Android app during a live call."""
    type: Literal[
        "call_connected",
        "assistant_token",
        "assistant_sentence",
        "assistant_thought",
        "assistant_done",
        "interrupted",
        "pong",
        "error",
        "call_ended"
    ]
    session_id: Optional[str] = None
    text: Optional[str] = None
    sentence: Optional[str] = None
    thought: Optional[str] = None
    index: Optional[int] = None
    duration_ms: Optional[float] = None
    error: Optional[str] = None
    timestamp: float = Field(default_factory=time.time)
