"""Token-safe endpoint probes for Thorondor model dependencies."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import httpx

ProbeStatus = Literal["ok", "auth_error", "unreachable", "model_not_found", "other"]


@dataclass(frozen=True)
class ProbeResult:
    status: ProbeStatus
    detail: str = ""


def _auth_headers(token: str | None) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"} if token else {}


def _clean_detail(text: str, token: str | None) -> str:
    if not token:
        return text
    return text.replace(token, "[redacted]")


def _status_from_response(response: httpx.Response, token: str | None) -> ProbeResult:
    detail = f"HTTP {response.status_code}"
    body = _clean_detail(response.text[:240], token)
    if response.status_code in (401, 403):
        return ProbeResult("auth_error", detail)
    if response.status_code in (404,):
        return ProbeResult("model_not_found", detail)
    if response.status_code == 400 and "model" in body.lower():
        return ProbeResult("model_not_found", "HTTP 400 (model)")
    if 200 <= response.status_code < 300:
        return ProbeResult("ok")
    if 500 <= response.status_code:
        return ProbeResult("other", detail)
    return ProbeResult("other", detail)


def _post_json(url: str, payload: dict, token: str | None, timeout: float = 30) -> ProbeResult:
    try:
        response = httpx.post(url, json=payload, headers=_auth_headers(token), timeout=timeout)
    except httpx.TransportError as exc:
        return ProbeResult("unreachable", type(exc).__name__)
    return _status_from_response(response, token)


def probe_embedding(base_url: str, model: str, token: str | None = None) -> ProbeResult:
    payload = {"input": "ping", "model": model}
    return _post_json(f"{base_url.rstrip('/')}/v1/embeddings", payload, token, timeout=30)


def probe_reranker(
    base_url: str,
    rerank_path: str,
    model: str,
    token: str | None = None,
) -> ProbeResult:
    payload = {"query": "ping", "documents": ["ping"], "model": model}
    rerank_url = f"{base_url.rstrip('/')}/{rerank_path.lstrip('/')}"
    return _post_json(rerank_url, payload, token, timeout=30)
