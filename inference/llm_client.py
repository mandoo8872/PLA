"""
Palia-Link AI — Hybrid LLM Client
Supports local Ollama and cloud-compatible (OpenAI API) backends
with automatic fallback.
"""

import asyncio
import json
import logging
import os
from abc import ABC, abstractmethod
from typing import AsyncGenerator, Optional

try:
    import aiohttp
except ImportError:
    aiohttp = None  # type: ignore

logger = logging.getLogger("palia_link")


# ======================================================================
# Abstract Base
# ======================================================================

class BaseLlmClient(ABC):
    """Interface that every backend must implement."""

    @abstractmethod
    async def check_health(self) -> bool: ...

    @abstractmethod
    async def chat(self, messages: list[dict]) -> str: ...

    @abstractmethod
    async def chat_stream(self, messages: list[dict]) -> AsyncGenerator[str, None]: ...

    @staticmethod
    def _fallback_response(messages: list[dict]) -> str:
        """Return a placeholder when the LLM is not available."""
        last_user = ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                last_user = msg.get("content", "")
                break
        return f"[🔌 LLM 미연결] {last_user[:80]}"


# ======================================================================
# Ollama Backend  (local)
# ======================================================================

class OllamaClient(BaseLlmClient):
    """Ollama REST API client."""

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

    async def check_health(self) -> bool:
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

    async def chat(self, messages: list[dict]) -> str:
        if aiohttp is None or not self._available:
            return self._fallback_response(messages)

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {"temperature": 0.3, "top_p": 0.9, "num_predict": 256},
        }
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.base_url}/api/chat",
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=self.timeout),
                ) as resp:
                    if resp.status != 200:
                        logger.warning("Ollama error %s", resp.status)
                        return self._fallback_response(messages)
                    data = await resp.json()
                    return data.get("message", {}).get("content", "").strip()
        except asyncio.TimeoutError:
            logger.warning("Ollama request timed out")
            return "[⏳ 번역 시간 초과]"
        except Exception as e:
            logger.error("Ollama call failed: %s", e)
            self._available = False
            return self._fallback_response(messages)

    async def chat_stream(self, messages: list[dict]) -> AsyncGenerator[str, None]:
        if aiohttp is None or not self._available:
            yield self._fallback_response(messages)
            return

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": True,
            "options": {"temperature": 0.3, "top_p": 0.9, "num_predict": 256},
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
            logger.error("Ollama stream failed: %s", e)
            yield "[⚠️ 번역 오류]"


# ======================================================================
# Cloud Backend  (OpenAI-compatible API)
# ======================================================================

class CloudLlmClient(BaseLlmClient):
    """
    Cloud backend compatible with the OpenAI chat-completions API.
    Configure via environment variables or constructor args:
      PLA_CLOUD_API_KEY, PLA_CLOUD_BASE_URL, PLA_CLOUD_MODEL
    """

    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4o-mini",
        timeout: float = 30.0,
    ):
        self.api_key = api_key or os.getenv("PLA_CLOUD_API_KEY", "")
        self.base_url = (base_url or os.getenv("PLA_CLOUD_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.getenv("PLA_CLOUD_MODEL", "gpt-4o-mini")
        self.timeout = timeout
        self._available = bool(self.api_key)

    async def check_health(self) -> bool:
        if not self.api_key or aiohttp is None:
            self._available = False
            return False
        try:
            headers = {"Authorization": f"Bearer {self.api_key}"}
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self.base_url}/models",
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    self._available = resp.status == 200
                    return self._available
        except Exception:
            self._available = False
            return False

    async def chat(self, messages: list[dict]) -> str:
        if not self._available or aiohttp is None:
            return self._fallback_response(messages)

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.3,
            "max_tokens": 256,
        }
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=self.timeout),
                ) as resp:
                    if resp.status != 200:
                        logger.warning("Cloud LLM error %s", resp.status)
                        return self._fallback_response(messages)
                    data = await resp.json()
                    return (
                        data.get("choices", [{}])[0]
                        .get("message", {})
                        .get("content", "")
                        .strip()
                    )
        except asyncio.TimeoutError:
            logger.warning("Cloud LLM timed out")
            return "[⏳ 번역 시간 초과]"
        except Exception as e:
            logger.error("Cloud LLM failed: %s", e)
            self._available = False
            return self._fallback_response(messages)

    async def chat_stream(self, messages: list[dict]) -> AsyncGenerator[str, None]:
        if not self._available or aiohttp is None:
            yield self._fallback_response(messages)
            return

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.3,
            "max_tokens": 256,
            "stream": True,
        }
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=self.timeout),
                ) as resp:
                    if resp.status != 200:
                        yield self._fallback_response(messages)
                        return
                    async for line in resp.content:
                        text = line.decode("utf-8", errors="ignore").strip()
                        if not text or text == "data: [DONE]":
                            continue
                        if text.startswith("data: "):
                            text = text[6:]
                        try:
                            chunk = json.loads(text)
                            delta = (
                                chunk.get("choices", [{}])[0]
                                .get("delta", {})
                                .get("content", "")
                            )
                            if delta:
                                yield delta
                        except json.JSONDecodeError:
                            continue
        except Exception as e:
            logger.error("Cloud stream failed: %s", e)
            yield "[⚠️ 번역 오류]"


# ======================================================================
# Factory  — backwards compatible
# ======================================================================

def create_llm_client(
    backend: str = "ollama",
    **kwargs,
) -> BaseLlmClient:
    """
    Create an LLM client by backend name.
      'ollama' → OllamaClient  (default)
      'cloud'  → CloudLlmClient
    """
    if backend == "cloud":
        return CloudLlmClient(**kwargs)
    return OllamaClient(**kwargs)


# Backward compatibility alias
LlmClient = OllamaClient
