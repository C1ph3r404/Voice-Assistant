import asyncio
import json
import logging
import time
import uuid
from typing import Dict, List, Optional
from fastapi import WebSocket, WebSocketDisconnect

from app.config import settings
from app.models.schemas import (
    CallClientMessage,
    CallServerMessage,
    ChatMessage,
)
from app.services.ollama_service import ollama_service
from app.utils.stream_parser import SentenceChunker

logger = logging.getLogger(__name__)

class CallSession:
    """
    Manages a real-time duplex live phone call session over WebSocket.
    Supports instant interruption / barge-in, token streaming, sentence chunking for TTS,
    and conversational context.
    """

    def __init__(self, websocket: WebSocket, session_id: Optional[str] = None):
        self.websocket = websocket
        self.session_id = session_id or str(uuid.uuid4())
        self.history: List[ChatMessage] = [
            ChatMessage(role="system", content=settings.LIVE_CALL_SYSTEM_PROMPT)
        ]
        self.active_task: Optional[asyncio.Task] = None
        self.is_active = True
        self.sentence_counter = 0

    async def send_event(self, message: CallServerMessage):
        """Send structured JSON event to mobile client."""
        try:
            await self.websocket.send_text(message.model_dump_json())
        except Exception as e:
            logger.warning(f"[{self.session_id}] Error sending message to client: {e}")

    async def interrupt(self):
        """Cancel any currently streaming assistant generation."""
        if self.active_task and not self.active_task.done():
            logger.info(f"[{self.session_id}] Interrupting in-flight assistant response.")
            self.active_task.cancel()
            try:
                await self.active_task
            except asyncio.CancelledError:
                pass
            self.active_task = None
            await self.send_event(CallServerMessage(
                type="interrupted",
                session_id=self.session_id,
            ))

    async def handle_user_speech(self, text: str):
        """Process incoming user speech transcript."""
        clean_text = text.strip()
        if not clean_text:
            return

        # If assistant was currently speaking, interrupt it first
        if self.active_task and not self.active_task.done():
            await self.interrupt()

        logger.info(f"[{self.session_id}] User said: {clean_text}")
        self.history.append(ChatMessage(role="user", content=clean_text))

        # Launch streaming response task
        self.sentence_counter = 0
        self.active_task = asyncio.create_task(self._stream_assistant_response())

    async def _stream_assistant_response(self):
        """Streams LLM tokens, sends token events, chunks sentences for TTS, and finishes turn."""
        start_time = time.time()
        full_response_text = []
        chunker = SentenceChunker(min_chunk_len=15)

        try:
            async for clean_token, thought_token, is_done in ollama_service.stream_chat(
                messages=self.history,
                capture_thoughts=True
            ):
                if thought_token:
                    # Optional thought event (for debug/inspection if client requests)
                    await self.send_event(CallServerMessage(
                        type="assistant_thought",
                        session_id=self.session_id,
                        thought=thought_token,
                    ))

                if clean_token:
                    full_response_text.append(clean_token)
                    # 1. Stream token for live subtitles/captions
                    await self.send_event(CallServerMessage(
                        type="assistant_token",
                        session_id=self.session_id,
                        text=clean_token,
                    ))

                    # 2. Check for completed sentences for immediate TTS playback
                    sentences = chunker.feed(clean_token)
                    for sent in sentences:
                        self.sentence_counter += 1
                        await self.send_event(CallServerMessage(
                            type="assistant_sentence",
                            session_id=self.session_id,
                            sentence=sent,
                            index=self.sentence_counter,
                        ))

            # Flush any trailing sentence content
            final_sentence = chunker.flush()
            if final_sentence:
                self.sentence_counter += 1
                await self.send_event(CallServerMessage(
                    type="assistant_sentence",
                    session_id=self.session_id,
                    sentence=final_sentence,
                    index=self.sentence_counter,
                ))

            total_text = "".join(full_response_text).strip()
            duration_ms = (time.time() - start_time) * 1000.0

            if total_text:
                self.history.append(ChatMessage(role="assistant", content=total_text))

            # Turn completed event
            await self.send_event(CallServerMessage(
                type="assistant_done",
                session_id=self.session_id,
                text=total_text,
                duration_ms=duration_ms,
            ))

        except asyncio.CancelledError:
            logger.info(f"[{self.session_id}] Generation task cancelled due to interruption.")
            # If partially generated text exists, we can optionally preserve it
            partial = "".join(full_response_text).strip()
            if partial:
                self.history.append(ChatMessage(role="assistant", content=partial + " [interrupted]"))
            raise
        except Exception as e:
            logger.error(f"[{self.session_id}] Error generating assistant response: {e}", exc_info=True)
            await self.send_event(CallServerMessage(
                type="error",
                session_id=self.session_id,
                error=f"Error generating response: {str(e)}"
            ))

    async def run(self):
        """Main WebSocket loop for the live phone call session."""
        try:
            # Send initial connection confirmation
            await self.send_event(CallServerMessage(
                type="call_connected",
                session_id=self.session_id,
                text="Connected to live voice call service.",
            ))

            while self.is_active:
                raw_data = await self.websocket.receive_text()
                try:
                    data = json.loads(raw_data)
                    client_msg = CallClientMessage(**data)
                except Exception as e:
                    await self.send_event(CallServerMessage(
                        type="error",
                        session_id=self.session_id,
                        error=f"Invalid message format: {str(e)}"
                    ))
                    continue

                if client_msg.type == "ping":
                    await self.send_event(CallServerMessage(
                        type="pong",
                        session_id=self.session_id
                    ))

                elif client_msg.type == "interrupt":
                    await self.interrupt()

                elif client_msg.type == "user_speech":
                    if client_msg.text:
                        await self.handle_user_speech(client_msg.text)

                elif client_msg.type == "end_call":
                    logger.info(f"[{self.session_id}] Client initiated end call.")
                    await self.interrupt()
                    await self.send_event(CallServerMessage(
                        type="call_ended",
                        session_id=self.session_id,
                        text="Call ended."
                    ))
                    self.is_active = False
                    break

        except WebSocketDisconnect:
            logger.info(f"[{self.session_id}] WebSocket disconnected by client.")
        except Exception as e:
            logger.error(f"[{self.session_id}] Unexpected error in call session: {e}", exc_info=True)
        finally:
            self.is_active = False
            if self.active_task and not self.active_task.done():
                self.active_task.cancel()
