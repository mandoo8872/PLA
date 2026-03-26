"""
Palia-Link AI — LLM Client (The Brain)
Async Ollama API client with model abstraction and streaming support.
"""

import asyncio
import json
import logging
from typing import AsyncGenerator, Optional

try:
    import aiohttp
except ImportError:
    aiohttp = None  # type: ignore

logger = logging.getLogger("palia_link")


class LlmClient:
    """
    Abstraction over the Ollama REST API.
    Supports model swapping via config and streaming responses.
    """

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "gemma2:9b",
        timeout: float = 30.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self._available = True

    # ------------------------------------------------------------------
    # Health check
    # ------------------------------------------------------------------

    async def check_health(self) -> bool:
        """Check if Ollama is reachable."""
        if aiohttp is None:
            self._available = False
            return False
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self.base_url}/api/tags",
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    self._available = resp.status == 200
                    return self._available
        except Exception:
            self._available = False
            return False

    # ------------------------------------------------------------------
    # Chat completion (non-streaming)
    # ------------------------------------------------------------------

    async def chat(self, messages: list[dict]) -> str:
        """
        Send a chat completion request and return the full response.
        Falls back to a placeholder if Ollama is unavailable.
        """
        if aiohttp is None or not self._available:
            return self._fallback_response(messages)

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": 0.3,
                "top_p": 0.9,
                "num_predict": 256,
            },
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.base_url}/api/chat",
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=self.timeout),
                ) as resp:
                    if resp.status != 200:
                        error_text = await resp.text()
                        logger.warning(f"Ollama error {resp.status}: {error_text}")
                        return self._fallback_response(messages)

                    data = await resp.json()
                    content = data.get("message", {}).get("content", "")
                    return content.strip()

        except asyncio.TimeoutError:
            logger.warning("Ollama request timed out")
            return "[⏳ 번역 시간 초과]"
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            self._available = False
            return self._fallback_response(messages)

    # ------------------------------------------------------------------
    # Streaming chat
    # ------------------------------------------------------------------

    async def chat_stream(self, messages: list[dict]) -> AsyncGenerator[str, None]:
        """
        Stream tokens from Ollama as they arrive.
        Yields individual token strings.
        """
        if aiohttp is None or not self._available:
            yield self._fallback_response(messages)
            return

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": 0.3,
                "top_p": 0.9,
                "num_predict": 256,
            },
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.base_url}/api/chat",
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=self.timeout),
                ) as resp:
                    if resp.status != 200:
                        yield self._fallback_response(messages)
                        return

                    async for line in resp.content:
                        if not line:
                            continue
                        try:
                            chunk = json.loads(line)
                            token = chunk.get("message", {}).get("content", "")
                            if token:
                                yield token
                            if chunk.get("done", False):
                                return
                        except json.JSONDecodeError:
                            continue

        except Exception as e:
            logger.error(f"LLM stream failed: {e}")
            yield "[⚠️ 번역 오류]"

    # ------------------------------------------------------------------
    # Fallback
    # ------------------------------------------------------------------

    @staticmethod
    def _fallback_response(messages: list[dict]) -> str:
        """Return a placeholder when Ollama is not available."""
        last_user = ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                last_user = msg.get("content", "")
                break
        return f"[🔌 Ollama 미연결] {last_user[:80]}"
