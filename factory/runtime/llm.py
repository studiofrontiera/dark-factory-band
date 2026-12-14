"""Minimal OpenAI-compatible chat client (stdlib only).

Works with any OpenAI-compatible endpoint that serves open-weight models:
Groq, OpenRouter, Together, a local Ollama or vLLM server, etc.
Configure with LLM_BASE_URL, LLM_MODEL and LLM_API_KEY.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass
class LLMConfig:
    base_url: str
    model: str
    api_key: str = ""
    temperature: float = 0.2
    timeout: float = 120.0

    @classmethod
    def from_env(cls, seat: str | None = None) -> "LLMConfig":
        # A seat may use its own model: LLM_MODEL_BUILDER=... overrides LLM_MODEL.
        def pick(name: str, default: str = "") -> str:
            if seat:
                v = os.environ.get(f"{name}_{seat.upper()}")
                if v:
                    return v
            return os.environ.get(name, default)

        base_url = pick("LLM_BASE_URL")
        model = pick("LLM_MODEL")
        if not base_url or not model:
            raise RuntimeError("Set LLM_BASE_URL and LLM_MODEL (see .env.example)")
        return cls(base_url=base_url.rstrip("/"), model=model, api_key=pick("LLM_API_KEY"))


class LLM:
    def __init__(self, cfg: LLMConfig):
        self.cfg = cfg

    def chat(self, messages: list[dict], tools: list[dict] | None = None) -> dict:
        """Return the assistant message dict (content and optional tool_calls)."""
        body: dict = {
            "model": self.cfg.model,
            "messages": messages,
            "temperature": self.cfg.temperature,
        }
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
        data = json.dumps(body).encode()
        headers = {"Content-Type": "application/json"}
        if self.cfg.api_key:
            headers["Authorization"] = f"Bearer {self.cfg.api_key}"
        last_err: Exception | None = None
        for attempt in range(4):
            req = urllib.request.Request(
                f"{self.cfg.base_url}/chat/completions", data=data, headers=headers
            )
            try:
                with urllib.request.urlopen(req, timeout=self.cfg.timeout) as resp:
                    payload = json.loads(resp.read())
                return payload["choices"][0]["message"]
            except urllib.error.HTTPError as e:  # rate limits on free tiers
                last_err = e
                if e.code in (429, 500, 502, 503):
                    time.sleep(2 ** attempt * 3)
                    continue
                raise
            except urllib.error.URLError as e:
                last_err = e
                time.sleep(2 ** attempt)
        raise RuntimeError(f"LLM call failed after retries: {last_err}")
