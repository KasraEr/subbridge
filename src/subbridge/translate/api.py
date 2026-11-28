"""Minimal clients for Anthropic and any OpenAI-compatible API (OpenAI, OpenRouter, Gemini, Ollama, ...)."""
from __future__ import annotations

import time

import requests

DEFAULTS = {
    "anthropic": {"model": "claude-sonnet-5-5", "base": "https://api.anthropic.com"},
    "openai": {"model": "gpt-4o", "base": "https://api.openai.com/v1"},
}


class ApiError(RuntimeError):
    pass


def complete(provider: str, api_key: str, model: str, system: str, user: str, base: str = "",
             max_tokens: int = 16000, timeout: int = 600) -> str:
    model = model or DEFAULTS[provider]["model"]
    base = (base or DEFAULTS[provider]["base"]).rstrip("/")
    for attempt in range(5):
        try:
            if provider == "anthropic":
                r = requests.post(f"{base}/v1/messages", timeout=timeout, headers={
                    "x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                    json={"model": model, "max_tokens": max_tokens, "system": system,
                          "messages": [{"role": "user", "content": user}]})
            else:
                headers = {"content-type": "application/json"}
                if api_key:
                    headers["authorization"] = f"Bearer {api_key}"
                r = requests.post(f"{base}/chat/completions", timeout=timeout, headers=headers,
                                  json={"model": model, "max_tokens": max_tokens,
                                        "messages": [{"role": "system", "content": system},
                                                     {"role": "user", "content": user}]})
            if r.status_code in (429, 500, 502, 503, 504, 529):
                time.sleep(min(60, 5 * 2 ** attempt))
                continue
            if r.status_code >= 400:
                raise ApiError(f"{provider} API error {r.status_code}: {r.text[:300]}")
            d = r.json()
            if provider == "anthropic":
                return "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text")
            return d["choices"][0]["message"]["content"]
        except requests.RequestException as e:
            if attempt == 4:
                raise ApiError(f"could not reach the {provider} API: {e}")
            time.sleep(5 * 2 ** attempt)
    raise ApiError(f"the {provider} API is busy; try again later")
