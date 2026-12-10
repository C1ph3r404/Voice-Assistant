import json
import time
from typing import AsyncGenerator
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.config import settings
from app.models.schemas import ChatMessage, ChatRequest, ChatResponse
from app.services.ollama_service import ollama_service

router = APIRouter(prefix="/api/chat", tags=["Chat"])

def ensure_system_prompt(messages: list[ChatMessage], custom_system: str | None = None) -> list[ChatMessage]:
    """Ensure conversation messages include a system prompt."""
    has_system = any(m.role == "system" for m in messages)
    if not has_system:
        system_content = custom_system or settings.CHAT_SYSTEM_PROMPT
        return [ChatMessage(role="system", content=system_content)] + messages
    return messages

@router.post("", response_model=ChatResponse)
async def chat_completion(request: ChatRequest):
    """
    Standard non-streaming chat endpoint.
    Filters out internal <think>...</think> reasoning tags and provides clean text.
    """
    messages = ensure_system_prompt(request.messages, request.system_prompt)
    target_model = request.model or settings.OLLAMA_MODEL

    try:
        clean_text, thoughts, duration_ms = await ollama_service.chat(
            messages=messages,
            model=target_model,
            temperature=request.temperature,
        )

        return ChatResponse(
            message=ChatMessage(role="assistant", content=clean_text),
            thought=thoughts if thoughts else None,
            model=target_model,
            duration_ms=duration_ms,
            done=True
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chat generation failed: {str(e)}")

@router.post("/stream")
async def chat_stream(request: ChatRequest):
    """
    Server-Sent Events (SSE) streaming chat endpoint.
    Streams clean assistant tokens, thought events, and completion metadata.
    """
    messages = ensure_system_prompt(request.messages, request.system_prompt)
    target_model = request.model or settings.OLLAMA_MODEL

    async def event_generator() -> AsyncGenerator[str, None]:
        start_time = time.time()
        try:
            async for clean_token, thought_token, is_done in ollama_service.stream_chat(
                messages=messages,
                model=target_model,
                temperature=request.temperature,
                capture_thoughts=True
            ):
                if thought_token:
                    yield f"data: {json.dumps({'type': 'thought', 'content': thought_token})}\n\n"
                if clean_token:
                    yield f"data: {json.dumps({'type': 'token', 'content': clean_token})}\n\n"
                if is_done:
                    duration_ms = (time.time() - start_time) * 1000.0
                    yield f"data: {json.dumps({'type': 'done', 'duration_ms': duration_ms})}\n\n"
                    break
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )
