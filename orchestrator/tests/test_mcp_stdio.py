import asyncio
import json
import re
import shlex
import shutil
import sys
import threading
from contextlib import asynccontextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import packages_distributions
from pathlib import Path, PurePosixPath

import anyio
import httpx2
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import MCPError
from thorondor_contracts import TargetWatch

from orchestrator.tests.test_mcp_wire import (
    ROOT,
    _free_port,
    _start_server,
    _stop_server,
    _wait_for_state,
)

STDIO_COMMAND = "from orchestrator.mcp_server import main; main()"
PAGE_URL = "https://a.test/article"
IMAGE_WORKDIR = PurePosixPath("/app")
WINDOWS_ONLY_PACKAGES = {"colorama", "pywin32", "tzdata"}
EXTRACTION_SCHEMA = {"type": "object", "properties": {"title": {"type": "string"}}}
SITE_POLICY = {
    "url": PAGE_URL,
    "sitemap": "only",
    "max_depth": 2,
    "max_pages": 3,
    "max_discovered_urls": 40,
    "include_parent_paths": True,
    "include_subdomains": False,
    "include_paths": ["/docs"],
    "exclude_paths": ["/private"],
    "query_parameters": "strip",
    "allowed_file_extensions": ["html"],
    "include_search": False,
}
TOOL_CALLS = {
    "web_search": {
        "query": "heat pumps in cold climates",
        "search_profile": "research",
        "token_budget": 500,
        "max_urls": 3,
        "freshness": "month",
        "domains": ["a.test"],
        "exclude_domains": ["b.test"],
        "decompose": False,
        "max_passages": 4,
        "include_raw_markdown": True,
        "topic": "science",
    },
    "web_fetch": {
        "urls": [PAGE_URL, "https://b.test/é"],
        "capabilities": ["markdown", "links"],
        "structured_formats": ["json_schema"],
        "extraction_schema": EXTRACTION_SCHEMA,
        "force_refresh": True,
        "stale_while_revalidate": False,
        "watch": TargetWatch(
            target={"css": "#price"}, desired={"text": "in stock"}
        ).model_dump(mode="json"),
    },
    "web_map": SITE_POLICY,
    "web_crawl": {
        **SITE_POLICY,
        "capabilities": ["markdown"],
        "structured_formats": ["tables", "json_schema"],
        "extraction_schema": EXTRACTION_SCHEMA,
    },
}
INVALID_CALLS = [
    ("web_search", {}),
    ("web_search", {"query": "x", "max_urls": "many"}),
    ("web_search", {"query": "x", "max_urls": 999}),
    ("web_search", {"query": "x", "freshness": "century"}),
    ("web_search", {"query": "x", "topic": "finance"}),
    ("web_fetch", {"urls": []}),
    ("web_fetch", {"urls": [PAGE_URL], "structured_formats": ["json_schema"]}),
    ("web_map", {"url": PAGE_URL, "max_depth": -1}),
    ("web_map", {"url": PAGE_URL, "sitemap": "sometimes"}),
    ("web_crawl", {"url": PAGE_URL, "max_pages": 10_000}),
    ("missing_tool", {}),
]


def _route(tool: str) -> str:
    return f"/v1/{tool.removeprefix('web_')}"


class RecordingService:
    def __init__(self, port: int = 0) -> None:
        self.requests: list[tuple[str, str, dict | None]] = []
        requests = self.requests

        class Handler(BaseHTTPRequestHandler):
            def _answer(self) -> None:
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                requests.append(
                    (self.command, self.path, json.loads(body) if body else None)
                )
                answer = json.dumps({"answered": self.path}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(answer)))
                self.end_headers()
                self.wfile.write(answer)

            do_GET = do_POST = _answer

            def log_message(self, *_args) -> None:
                return

        self._server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}"

    def __enter__(self) -> "RecordingService":
        threading.Thread(target=self._server.serve_forever, args=(0.01,), daemon=True).start()
        return self

    def __exit__(self, *_exc_info) -> None:
        self._server.shutdown()
        self._server.server_close()


@asynccontextmanager
async def _agent_session(
    service_url: str,
    environment: dict[str, str] | None = None,
    cwd: Path = ROOT,
    command: str = STDIO_COMMAND,
):
    server = StdioServerParameters(
        command=sys.executable,
        args=["-B", "-c", command],
        cwd=cwd,
        env={**(environment or {}), "THORONDOR_BASE_URL": service_url},
    )
    async with stdio_client(server) as (read_stream, write_stream):
        async with ClientSession(
            read_stream, write_stream, read_timeout_seconds=20
        ) as session:
            await session.initialize()
            yield session


@asynccontextmanager
async def _http_session(service_url: str):
    async with streamable_http_client(f"{service_url}/mcp") as (read_stream, write_stream):
        async with ClientSession(
            read_stream, write_stream, read_timeout_seconds=20
        ) as session:
            await session.initialize()
            yield session


@pytest.fixture(scope="module")
def service_url():
    process, base_url = _start_server()
    try:
        yield base_url
    finally:
        _stop_server(process)


@pytest.fixture
def service_with_one_fetch_slot():
    process, base_url = _start_server(block_fetch=True)
    try:
        yield base_url
    finally:
        _stop_server(process)


def test_each_stdio_tool_reaches_the_service_once_with_its_arguments():
    async def exercise():
        with RecordingService() as service:
            async with _agent_session(service.url) as session:
                results = [
                    await session.call_tool(tool, arguments)
                    for tool, arguments in TOOL_CALLS.items()
                ]
        return service.requests, results

    requests, results = anyio.run(exercise)

    assert requests == [
        ("POST", _route(tool), arguments) for tool, arguments in TOOL_CALLS.items()
    ]
    assert [result.is_error for result in results] == [False] * len(TOOL_CALLS)
    assert [result.structured_content for result in results] == [
        {"answered": _route(tool)} for tool in TOOL_CALLS
    ]


def test_stdio_server_starts_no_pipeline_in_a_container_with_crawl_jobs_enabled(tmp_path):
    lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    environment = dict(
        line.split("=", 1) for line in lines if line and not line.startswith("#")
    )

    async def exercise():
        with RecordingService() as service, RecordingService() as dependency:
            environment.update(
                {
                    "SEARXNG_URL": dependency.url,
                    "CRAWL4AI_URL": dependency.url,
                    "CHUNKER_URL": dependency.url,
                    "RERANKER_ENDPOINT": dependency.url,
                    "LLM_ENDPOINT": dependency.url,
                    "LLM_MODEL": "planner",
                    "PAGE_CACHE_ENABLED": "true",
                    "PAGE_CACHE_PATH": str(tmp_path / "page-cache.sqlite3"),
                    "CRAWL_JOBS_ENABLED": "true",
                    "CRAWL_JOB_PATH": str(tmp_path / "crawl-jobs.sqlite3"),
                }
            )
            async with _agent_session(service.url, environment) as session:
                await session.call_tool("web_search", {"query": "x"})
        return service.requests, dependency.requests

    service_requests, dependency_requests = anyio.run(exercise)

    assert dependency_requests == []
    assert service_requests == [("POST", "/v1/search", {"query": "x"})]
    assert list(tmp_path.iterdir()) == []


def test_stopped_service_is_unreachable_until_it_runs_again():
    port = _free_port()

    async def exercise():
        async with _agent_session(f"http://127.0.0.1:{port}") as session:
            while_stopped = await asyncio.gather(
                *(
                    session.call_tool(tool, arguments)
                    for tool, arguments in TOOL_CALLS.items()
                )
            )
            with RecordingService(port):
                after_start = await session.call_tool("web_search", {"query": "x"})
        return while_stopped, after_start

    while_stopped, after_start = anyio.run(exercise)

    assert [result.is_error for result in while_stopped] == [True] * len(TOOL_CALLS)
    assert [result.structured_content["error"] for result in while_stopped] == [
        "thorondor_unreachable"
    ] * len(TOOL_CALLS)
    assert after_start.structured_content == {"answered": "/v1/search"}


def test_two_agent_sessions_share_the_slots_of_the_one_service(service_with_one_fetch_slot):
    fetch = ("web_fetch", {"urls": [PAGE_URL]})

    async def exercise():
        async with (
            httpx2.AsyncClient(base_url=service_with_one_fetch_slot) as control,
            _agent_session(service_with_one_fetch_slot) as first_agent,
            _agent_session(service_with_one_fetch_slot) as second_agent,
        ):
            running = asyncio.create_task(first_agent.call_tool(*fetch))
            await _wait_for_state(control, lambda state: state["fetch_started"])
            refused = await second_agent.call_tool(*fetch)
            await control.post("/__conformance__/release")
            return await running, refused, await second_agent.call_tool(*fetch)

    first, refused, second = anyio.run(exercise)

    assert refused.structured_content == {
        "error": "capacity_unavailable",
        "status_code": 429,
        "route": "fetch",
        "retry_after_s": 1,
    }
    for result in (first, second):
        assert result.structured_content["results"][0]["outcome"] == "content"


def test_stdio_tools_are_the_tools_of_the_service(service_url):
    async def exercise():
        async with (
            _agent_session(service_url) as over_stdio,
            _http_session(service_url) as over_http,
        ):
            return await over_stdio.list_tools(), await over_http.list_tools()

    over_stdio, over_http = anyio.run(exercise)

    assert [tool.name for tool in over_stdio.tools] == list(TOOL_CALLS)
    assert over_stdio.tools == over_http.tools


def test_stdio_argument_errors_are_the_errors_of_the_service(service_url):
    async def outcome(session, tool, arguments):
        try:
            result = await session.call_tool(tool, arguments)
        except MCPError as exc:
            return exc.error.model_dump()
        assert result.is_error, (tool, arguments)
        return result.model_dump(mode="json")

    async def exercise():
        async with (
            _agent_session(service_url) as over_stdio,
            _http_session(service_url) as over_http,
        ):
            return [
                [await outcome(session, *call) for call in INVALID_CALLS]
                for session in (over_stdio, over_http)
            ]

    over_stdio, over_http = anyio.run(exercise)

    assert over_stdio == over_http


def test_unknown_mcp_tool_is_a_top_level_invalid_params_error():
    async def exercise():
        with RecordingService() as service:
            async with _agent_session(service.url) as session:
                with pytest.raises(MCPError) as exc_info:
                    await session.call_tool("missing_tool", {})
        return exc_info.value, service.requests

    error, requests = anyio.run(exercise)

    assert error.code == -32602
    assert error.message == "Unknown tool"
    assert requests == []


def test_stdio_mcp_serializes_exact_evidence_spans(service_url):
    async def exercise():
        async with _agent_session(service_url) as session:
            return await session.call_tool("web_search", {"query": "x"})

    output = anyio.run(exercise).structured_content

    passage = output["passages"][0]
    citation = output["citations"][0]
    assert passage["verbatim"] is True
    assert passage["document_id"] == citation["document_id"]
    assert passage["evidence_id"] == citation["evidence_spans"][0]["evidence_id"]


def test_stdio_mcp_serializes_fetch_outcomes(service_url):
    async def exercise():
        async with _agent_session(service_url) as session:
            return await session.call_tool("web_fetch", {"urls": [PAGE_URL]})

    output = anyio.run(exercise).structured_content

    assert output["schema_version"] == "thorondor.fetch.v1"
    assert output["results"][0]["outcome"] == "content"


def _files_of_the_orchestrator_image() -> dict[PurePosixPath, Path]:
    dockerfile = (ROOT / "orchestrator/Dockerfile").read_text(encoding="utf-8")
    files = {}
    for instruction in dockerfile.replace("\\\n", " ").splitlines():
        if not instruction.startswith("COPY "):
            continue
        *sources, destination = (
            part for part in shlex.split(instruction)[1:] if not part.startswith("--")
        )
        target = IMAGE_WORKDIR / destination
        for source in (path for pattern in sources for path in ROOT.glob(pattern)):
            if source.is_file():
                files[target / source.name if destination.endswith("/") else target] = source
                continue
            for path in source.rglob("*"):
                if path.is_file() and "__pycache__" not in path.parts:
                    files[target / path.relative_to(source).as_posix()] = path
    return files


def _modules_missing_from_the_orchestrator_image(copied: set[str]) -> list[str]:
    def normalized(package: str) -> str:
        return re.sub(r"[-_.]+", "-", package).lower()

    lock = (ROOT / "orchestrator/requirements.lock").read_text(encoding="utf-8")
    installed = {
        normalized(package) for package in re.findall(r"^([\w.-]+)[^=\n]*==", lock, re.MULTILINE)
    } | WINDOWS_ONLY_PACKAGES
    return sorted(
        module
        for module, packages in packages_distributions().items()
        if module not in copied and installed.isdisjoint(map(normalized, packages))
    )


def test_orchestrator_image_gets_only_the_relay_of_the_command_package():
    command_package = IMAGE_WORKDIR / "thorondor_cli"

    copied = {
        path.relative_to(command_package).as_posix()
        for path in _files_of_the_orchestrator_image()
        if path.is_relative_to(command_package)
    }

    assert copied == {"__init__.py", "mcp_proxy.py"}


def test_service_user_can_enter_each_directory_that_the_orchestrator_image_copies():
    dockerfile = (ROOT / "orchestrator/Dockerfile").read_text(encoding="utf-8")

    modes = {
        directory: int(mode, 8)
        for mode, directory in re.findall(
            r"^COPY .*--chmod=(\d+) .* (\S+/)$", dockerfile, re.MULTILINE
        )
    }

    assert "./thorondor_cli/" in modes
    assert [directory for directory, mode in modes.items() if not mode & 0o001] == []


def test_stdio_command_works_with_only_the_files_and_packages_of_the_image(tmp_path):
    files = {
        path.relative_to(IMAGE_WORKDIR): source
        for path, source in _files_of_the_orchestrator_image().items()
        if "tests" not in path.parts
    }
    for path, source in files.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, tmp_path / path)
    missing = _modules_missing_from_the_orchestrator_image(
        {path.parts[0].removesuffix(".py") for path in files}
    )
    assert {"pytest", "textual"} & set(missing)
    command_in_image = f"""
import sys

class MissingFromImage:
    @staticmethod
    def find_spec(name, path=None, target=None):
        if name.partition(".")[0] in {missing!r}:
            raise ModuleNotFoundError(f"No module named {{name!r}}", name=name)

standard_finders = [
    finder for finder in sys.meta_path if finder.__module__.startswith("_frozen_importlib")
]
sys.meta_path[:] = [MissingFromImage, *standard_finders]
{STDIO_COMMAND}
"""

    async def exercise():
        with RecordingService() as service:
            async with _agent_session(
                service.url, cwd=tmp_path, command=command_in_image
            ) as session:
                return await session.call_tool("web_search", {"query": "x"})

    result = anyio.run(exercise)

    assert result.structured_content == {"answered": "/v1/search"}
