"""Configurable LLM and embedding provider abstraction with deterministic offline fallback."""

import hashlib
import json
import math
import re
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger("peopleflow.ai.provider")


def deterministic_embedding(text: str, dimensions: int = 384) -> List[float]:
    """Generate a deterministic, L2-normalized semantic feature hash embedding for offline/mock RAG."""
    vec = [0.0] * dimensions
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    if not tokens:
        return vec

    # Include unigrams and bigrams for richer semantic matching
    features = list(tokens) + [f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)]
    for feat in features:
        digest = hashlib.sha256(feat.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % dimensions
        sign = 1.0 if (digest[4] % 2 == 0) else -1.0
        weight = 1.5 if "_" in feat else 1.0
        vec[idx] += sign * weight

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class AIProviderClient:
    """Provider-agnostic AI client supporting mock, OpenAI-compatible, and Gemini APIs."""

    def __init__(self):
        self.provider = settings.AI_PROVIDER.lower()
        self.model = settings.AI_MODEL
        self.api_key = settings.AI_API_KEY
        self.base_url = settings.AI_BASE_URL.rstrip("/") if settings.AI_BASE_URL else ""
        self.embedding_dim = settings.EMBEDDING_DIMENSIONS

    @property
    def is_live_llm_configured(self) -> bool:
        return self.provider in {"openai", "openai_compatible", "gemini"} and bool(self.api_key)

    def complete_json(self, system_prompt: str, user_prompt: str) -> Optional[Dict[str, Any]]:
        """Call configured LLM for structured JSON output; return None if mock or unavailable."""
        if not self.is_live_llm_configured:
            return None
        try:
            if self.provider in {"openai", "openai_compatible"}:
                base = self.base_url or "https://api.openai.com/v1"
                resp = httpx.post(
                    f"{base}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                    json={
                        "model": self.model,
                        "temperature": 0.1,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                    timeout=15.0,
                )
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                return json.loads(content)

            if self.provider == "gemini":
                model_name = self.model or "gemini-2.0-flash"
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
                resp = httpx.post(
                    url,
                    params={"key": self.api_key},
                    json={
                        "contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
                        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
                    },
                    timeout=15.0,
                )
                resp.raise_for_status()
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                return json.loads(text)
        except Exception as exc:
            logger.warning("Live LLM call failed (%s); falling back to deterministic classifier: %s", self.provider, exc)
            return None
        return None

    def complete_text(self, system_prompt: str, user_prompt: str) -> Optional[str]:
        """Call configured LLM for grounded RAG response text; return None if mock or unavailable."""
        if not self.is_live_llm_configured:
            return None
        try:
            if self.provider in {"openai", "openai_compatible"}:
                base = self.base_url or "https://api.openai.com/v1"
                resp = httpx.post(
                    f"{base}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                    json={
                        "model": self.model,
                        "temperature": 0.1,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                    timeout=15.0,
                )
                resp.raise_for_status()
                return resp.json()["choices"][0]["message"]["content"]

            if self.provider == "gemini":
                model_name = self.model or "gemini-2.0-flash"
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
                resp = httpx.post(
                    url,
                    params={"key": self.api_key},
                    json={
                        "contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
                        "generationConfig": {"temperature": 0.1},
                    },
                    timeout=15.0,
                )
                resp.raise_for_status()
                return resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as exc:
            logger.warning("Live LLM RAG synthesis failed (%s); using extractive fallback: %s", self.provider, exc)
            return None
        return None

    def embed_text(self, text: str) -> List[float]:
        """Generate an embedding vector using configured provider or deterministic fallback."""
        if self.provider in {"openai", "openai_compatible"} and self.api_key:
            try:
                base = self.base_url or "https://api.openai.com/v1"
                resp = httpx.post(
                    f"{base}/embeddings",
                    headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                    json={"model": settings.EMBEDDING_MODEL, "input": text},
                    timeout=15.0,
                )
                resp.raise_for_status()
                return resp.json()["data"][0]["embedding"]
            except Exception as exc:
                logger.warning("Embedding API call failed; falling back to deterministic embedding: %s", exc)
        return deterministic_embedding(text, self.embedding_dim)


ai_client = AIProviderClient()
