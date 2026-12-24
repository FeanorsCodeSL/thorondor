"""FastAPI app for Thorondor."""
import asyncio
import json
from collections.abc import AsyncIterator, Awaitable, Callable, Coroutine
from contextlib import asynccontextmanager, suppress
from typing import Any

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from mcp_types import HEADER_MISMATCH
from pydantic import BaseModel
from starlette.types import ASGIApp, Receive, Scope, Send

from . import resource_policy as resource_policy_module
from .fetch_pipeline import run_fetch
from .mcp_server import build_mcp_http_app, mcp
from .models import (
    CrawlRequest,
    CrawlResponse,
    FetchRequest,
    FetchResponse,
    MapRequest,
    MapResponse,
    SearchRequest,
    SearchResponse,
)
from .observability import configure_json_logging, new_request_id, reset_request_id, set_request_id
from .pipeline import PipelineDeps, SearchDependencyUnavailable, run_search
from .pipeline_seams import build_deps_from_settings
from .resource_policy import CapacityUnavailable, RouteDeadlineExceeded
from .settings import Settings, load_settings
from .site_pipeline import run_crawl, run_map

ResourcePolicy = resource_policy_module.ResourcePolicy
RuntimeAdmission = resource_policy_module.RuntimeAdmission


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    global _mcp_http_app
    runtime_deps = get_deps()
    try:
        _mcp_http_app = build_mcp_http_app(
            runtime_deps.mcp_allowed_hosts,
            runtime_deps.mcp_allowed_origins,
        )
        async with mcp.session_manager.run():
            yield
    finally:
        _mcp_http_app = None
        await close_runtime_clients()


app = FastAPI(title="thorondor", lifespan=lifespan, redirect_slashes=False)
deps: PipelineDeps | None = None
settings: Settings | None = None
_mcp_http_app: ASGIApp | None = None


async def _dispatch_mcp_http(scope: Scope, receive: Receive, send: Send) -> None:
    if _mcp_http_app is None:
        if scope["type"] != "http":
            raise RuntimeError("MCP HTTP transport is not running")
        response = JSONResponse(
            status_code=503,
            content={"detail": {"reason": "mcp_not_ready"}},
        )
        await response(scope, receive, send)
        return
    await _mcp_http_app(scope, receive, send)


def _normalize_mcp_request(request: Request) -> bool:
    is_mcp_request = request.scope["path"] in {"/mcp", "/mcp/"}
    if is_mcp_request:
        request.scope["headers"] = [
            (name, value.strip(b" \t")) if name.lower().startswith(b"mcp-") else (name, value)
            for name, value in request.scope["headers"]
        ]
    if request.scope["path"] == "/mcp":
        request.scope["path"] = "/mcp/"
    return is_mcp_request


def _with_request_id(response: Response, request_id: str) -> Response:
    response.headers["X-Request-ID"] = request_id
    return response


def _request_body_too_large_response(max_body_bytes: int) -> JSONResponse:
    return JSONResponse(
        status_code=413,
        content={
            "detail": {
                "reason": "request_body_too_large",
                "max_bytes": max_body_bytes,
            }
        },
    )


def _declared_body_exceeds_limit(request: Request, max_body_bytes: int) -> bool:
    content_length = request.headers.get("content-length")
    if content_length is None:
        return False
    try:
        return int(content_length) > max_body_bytes
    except ValueError:
        return False


def _mcp_header_mismatch_response(body: bytes, request: Request) -> JSONResponse | None:
    try:
        payload = json.loads(body)
    except (ValueError, RecursionError):
        payload = None
    params = payload.get("params") if isinstance(payload, dict) else None
    meta = params.get("_meta") if isinstance(params, dict) else None
    if (
        not isinstance(meta, dict)
        or "io.modelcontextprotocol/protocolVersion" not in meta
        or "mcp-protocol-version" in request.headers
    ):
        return None
    return JSONResponse(
        status_code=400,
        content={
            "jsonrpc": "2.0",
            "id": payload.get("id") if isinstance(payload, dict) else None,
            "error": {
                "code": HEADER_MISMATCH,
                "message": (
                    "mcp-protocol-version header does not match "
                    "the request envelope's protocol version"
                ),
            },
        },
    )


async def _transport_preflight_response(
    request: Request, is_mcp_request: bool
) -> JSONResponse | None:
    if request.method not in {"POST", "PUT", "PATCH"}:
        return None
    max_body_bytes = get_deps().resource_policy.max_request_body_bytes
    if _declared_body_exceeds_limit(request, max_body_bytes):
        return _request_body_too_large_response(max_body_bytes)
    body = await request.body()
    if len(body) > max_body_bytes:
        return _request_body_too_large_response(max_body_bytes)
    if not is_mcp_request:
        return None
    return _mcp_header_mismatch_response(body, request)


@app.middleware("http")
async def route_mcp_without_redirect(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    is_mcp_request = _normalize_mcp_request(request)
    request_id = request.headers.get("X-Request-ID") or new_request_id()
    token = set_request_id(request_id)
    try:
        preflight_response = await _transport_preflight_response(request, is_mcp_request)
        if preflight_response is not None:
            return _with_request_id(preflight_response, request_id)
        response = await call_next(request)
        return _with_request_id(response, request_id)
    finally:
        reset_request_id(token)


def get_settings() -> Settings:
    global settings
    if settings is None:
        settings = load_settings()
        configure_json_logging(settings.log_level)
    return settings


def get_deps() -> PipelineDeps:
    global deps
    if deps is None:
        deps = build_deps_from_settings(get_settings())
    return deps


async def close_runtime_clients() -> None:
    global deps
    if deps is not None:
        close = getattr(deps, "aclose", None)
        if close is not None:
            await close()
        deps = None


TRANSPORT_ERROR_RESPONSES = {
    413: {"description": "Request body exceeds the configured byte limit"},
    429: {"description": "No process-wide request slot became available"},
    500: {"description": "Response exceeds the configured byte limit"},
    504: {"description": "The configured route deadline expired"},
}
SEARCH_ERROR_RESPONSES = {
    **TRANSPORT_ERROR_RESPONSES,
    503: {"description": "Search dependency unavailable"},
}


async def _wait_for_disconnect(request: Request) -> None:
    while True:
        disconnected = await request.is_disconnected()
        if asyncio.current_task().cancelling():
            raise asyncio.CancelledError
        if disconnected:
            return
        await asyncio.sleep(0.05)


async def _run_http_operation(
    request: Request,
    operation: Coroutine[Any, Any, BaseModel],
) -> Response:
    task = asyncio.create_task(operation)
    disconnect = asyncio.create_task(_wait_for_disconnect(request))
    try:
        done, _pending = await asyncio.wait(
            {task, disconnect},
            return_when=asyncio.FIRST_COMPLETED,
        )
        if task in done:
            response = await task
        else:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            raise HTTPException(
                status_code=499,
                detail={"reason": "client_disconnected"},
            )
    except CapacityUnavailable as exc:
        raise HTTPException(
            status_code=429,
            detail={"reason": "capacity_unavailable", "route": exc.route},
            headers={"Retry-After": str(exc.retry_after_s)},
        ) from exc
    except RouteDeadlineExceeded as exc:
        raise HTTPException(
            status_code=504,
            detail={"reason": exc.reason, "route": exc.route},
        ) from exc
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError, Exception):
            await task
        disconnect.cancel()
        with suppress(asyncio.CancelledError):
            await disconnect
    encoded = response.model_dump_json().encode("utf-8")
    max_response_bytes = get_deps().resource_policy.max_response_body_bytes
    if len(encoded) > max_response_bytes:
        raise HTTPException(
            status_code=500,
            detail={"reason": "response_body_too_large"},
        )
    return Response(content=encoded, media_type="application/json")


@app.post("/v1/search", response_model=SearchResponse, responses=SEARCH_ERROR_RESPONSES)
@app.post("/search", response_model=SearchResponse, responses=SEARCH_ERROR_RESPONSES)
async def search(req: SearchRequest, request: Request) -> Response:
    try:
        return await _run_http_operation(
            request,
            run_search(req, get_deps()),
        )
    except SearchDependencyUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail={"dependency": exc.dependency, "reason": exc.reason},
        ) from exc


@app.post("/v1/fetch", response_model=FetchResponse, responses=TRANSPORT_ERROR_RESPONSES)
async def fetch(req: FetchRequest, request: Request) -> Response:
    return await _run_http_operation(
        request,
        run_fetch(req, get_deps()),
    )


@app.post("/v1/map", response_model=MapResponse, responses=TRANSPORT_ERROR_RESPONSES)
async def map_site(req: MapRequest, request: Request) -> Response:
    return await _run_http_operation(
        request,
        run_map(req, get_deps()),
    )


@app.post("/v1/crawl", response_model=CrawlResponse, responses=TRANSPORT_ERROR_RESPONSES)
async def crawl_site(req: CrawlRequest, request: Request) -> Response:
    return await _run_http_operation(
        request,
        run_crawl(req, get_deps()),
    )


@app.get("/health", response_model=None)
async def health() -> dict[str, str]:
    return {"status": "ok"}

app.mount("/mcp", _dispatch_mcp_http)
