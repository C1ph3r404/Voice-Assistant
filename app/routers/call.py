import logging
from typing import Optional
from fastapi import APIRouter, WebSocket, Query
from app.services.call_session import CallSession

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Live Phone Call"])

@router.websocket("/ws/call")
async def websocket_call_endpoint(
    websocket: WebSocket,
    session_id: Optional[str] = Query(None, description="Optional custom session identifier")
):
    """
    Real-time Duplex Live Phone Call Endpoint.
    Connects Android Voice Assistant via WebSocket to converse with assistant.
    Features:
    - Real-time token streaming
    - Automatic sentence chunking for low-latency TTS playback on Android
    - Instant barge-in / interruption handling when user speaks
    - Spoken conversational prompt filtering out markdown and thought tokens
    - Keep-alive heartbeat (ping / pong)
    """
    await websocket.accept()
    session = CallSession(websocket=websocket, session_id=session_id)
    logger.info(f"Accepted live phone call session: {session.session_id}")
    await session.run()
