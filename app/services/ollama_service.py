import json
import logging
from typing import AsyncGenerator, Dict, List, Optional, Tuple
import httpx
from app.config import settings
from app.models.schemas import ChatMessage, ModelInfo
from app.utils.stream_parser import ThinkTagFilter

logger = logging.getLogger(__name__)

class OllamaService:
    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[float] = None
    ):
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self.default_model = model or settings.OLLAMA_MODEL
        self.timeout = timeout or settings.OLLAMA_TIMEOUT_SECONDS

    async def check_health(self) -> Tuple[bool, bool]:
        """
        Check if Ollama is reachable and if the target model is installed.
        Returns: (is_reachable, is_model_available)
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(f"{self.base_url}/api/tags")
                if res.status_code == 200:
                    data = res.json()
                    models = [m.get("name") for m in data.get("models", [])]
                    model_found = any(self.default_model in m for m in models)
                    return True, model_found
                return False, False
        except Exception as e:
            logger.warning(f"Failed to reach Ollama at {self.base_url}: {e}")
            return False, False

    async def list_models(self) -> List[ModelInfo]:
        """List all models available in Ollama."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                res = await client.get(f"{self.base_url}/api/tags")
                if res.status_code == 200:
                    data = res.json()
                    return [
                        ModelInfo(
                            name=m.get("name", ""),
                            size=m.get("size"),
                            modified_at=m.get("modified_at")
                        )
                        for m in data.get("models", [])
                    ]
        except Exception as e:
            logger.error(f"Error fetching Ollama models: {e}")
        return []

    async def chat(
        self,
        messages: List[ChatMessage],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> Tuple[str, str, float]:
        """
        Execute non-streaming chat completion.
        Returns: (clean_response, thoughts, total_duration_ms)
        """
        target_model = model or self.default_model
        payload = {
            "model": target_model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "options": {
                "temperature": temperature if temperature is not None else settings.TEMPERATURE,
                "top_p": settings.TOP_P,
            }
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            res = await client.post(f"{self.base_url}/api/chat", json=payload)
            res.raise_for_status()
            data = res.json()
            raw_content = data.get("message", {}).get("content", "")
            duration_ns = data.get("total_duration", 0)
            duration_ms = duration_ns / 1_000_000.0 if duration_ns else 0.0

            # Filter think tags
            filter_engine = ThinkTagFilter(capture_thoughts=True)
            clean, thoughts = filter_engine.process_token(raw_content)
            clean_flush, thought_flush = filter_engine.flush()
            
            final_clean = (clean + clean_flush).strip()
            final_thought = (thoughts + thought_flush).strip()

            return final_clean, final_thought, duration_ms

    async def stream_chat(
        self,
        messages: List[ChatMessage],
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        capture_thoughts: bool = True
    ) -> AsyncGenerator[Tuple[str, str, bool], None]:
        """
        Stream tokens from Ollama chat API.
        Yields: (clean_token, thought_token, is_done)
        """
        target_model = model or self.default_model
        payload = {
            "model": target_model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": True,
            "options": {
                "temperature": temperature if temperature is not None else settings.TEMPERATURE,
                "top_p": settings.TOP_P,
            }
        }

        tag_filter = ThinkTagFilter(capture_thoughts=capture_thoughts)

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            async with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                        raw_token = chunk.get("message", {}).get("content", "")
                        done = chunk.get("done", False)

                        clean_part, thought_part = tag_filter.process_token(raw_token)
                        if clean_part or thought_part:
                            yield clean_part, thought_part, False

                        if done:
                            clean_rem, thought_rem = tag_filter.flush()
                            if clean_rem or thought_rem:
                                yield clean_rem, thought_rem, False
                            yield "", "", True
                            break
                    except json.JSONDecodeError:
                        continue

ollama_service = OllamaService()
