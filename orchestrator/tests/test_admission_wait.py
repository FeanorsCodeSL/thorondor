import asyncio
from dataclasses import dataclass

import httpx
import pytest

import orchestrator.app as appmod
import orchestrator.mcp_server as mcpmod
from orchestrator import fakes
from orchestrator.resource_policy import ResourcePolicy, RuntimeAdmission
from orchestrator.tests.virtual_time import run_in_virtual_time

SHIPPED_ADMISSION_WAIT_S = 30
PAGE_URL = "https://a.test/article"
SITE_ARGUMENTS = {"url": PAGE_URL, "sitemap": "skip", "max_pages": 1}


@dataclass(frozen=True)
class Operation:
    route: str
    arguments: dict
    slots: int


OPERATIONS = [
    Operation("search", {"query": "x"}, 4),
    Operation("fetch", {"urls": [PAGE_URL]}, 8),
    Operation("map", SITE_ARGUMENTS, 4),
    Operation("crawl", SITE_ARGUMENTS, 2),
]


async def _over_rest(operation: Operation) -> dict:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=appmod.app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(f"/v1/{operation.route}", json=operation.arguments)
    if response.is_success:
        return response.json()
    detail = response.json()["detail"]
    return {
        "error": detail["reason"],
        "status_code": response.status_code,
        "route": detail["route"],
        "retry_after_s": int(response.headers["Retry-After"]),
    }


async def _over_mcp(operation: Operation) -> dict:
    result = await mcpmod.mcp.call_tool(f"web_{operation.route}", operation.arguments)
    return result.structured_content


each_operation = pytest.mark.parametrize(
    "operation", OPERATIONS, ids=lambda operation: operation.route
)
each_surface = pytest.mark.parametrize("call", [_over_rest, _over_mcp], ids=["rest", "mcp"])


@pytest.fixture
def serve(monkeypatch):
    def install(**overrides):
        deps = fakes.deps(**overrides)
        monkeypatch.setattr(appmod, "deps", deps)
        monkeypatch.setattr(mcpmod, "deps_override", deps)
        return deps

    return install


class OccupiedSlots:
    def __init__(self, deps, operation: Operation) -> None:
        take_slot = getattr(deps.admission, f"{operation.route}_slot")
        self._slots = [take_slot() for _ in range(operation.slots)]

    async def __aenter__(self) -> "OccupiedSlots":
        for slot in self._slots:
            await slot.__aenter__()
        return self

    async def __aexit__(self, *_exc_info) -> None:
        while self._slots:
            await self.release_one()

    async def release_one(self) -> None:
        await self._slots.pop().__aexit__(None, None, None)


def _now() -> float:
    return asyncio.get_running_loop().time()


@each_surface
@each_operation
def test_request_over_the_limit_waits_for_a_free_slot_and_then_runs(serve, operation, call):
    async def exercise():
        async with OccupiedSlots(serve(), operation) as occupied:
            request = asyncio.create_task(call(operation))
            await asyncio.sleep(SHIPPED_ADMISSION_WAIT_S - 1)
            assert not request.done(), request.result()
            await occupied.release_one()
            return await request

    body, _ = run_in_virtual_time(exercise)

    assert body.get("schema_version") == f"thorondor.{operation.route}.v1", body


@each_surface
@each_operation
def test_request_that_outlasts_the_admission_wait_gets_the_capacity_error(
    serve, operation, call
):
    async def exercise():
        async with OccupiedSlots(serve(), operation):
            started = _now()
            body = await call(operation)
            return body, _now() - started

    (body, waited_s), _ = run_in_virtual_time(exercise)

    assert body == {
        "error": "capacity_unavailable",
        "status_code": 429,
        "route": operation.route,
        "retry_after_s": 1,
    }
    assert waited_s == pytest.approx(SHIPPED_ADMISSION_WAIT_S, abs=0.1)


def test_fifth_search_runs_after_one_of_four_running_searches_ends(serve):
    class GatedDiscovery(fakes.FakeDiscovery):
        def __init__(self) -> None:
            super().__init__()
            self.queries: list[str] = []
            self.gates = {f"question {number}": asyncio.Event() for number in range(1, 6)}

        async def search(self, query, *sources_and_freshness):
            self.queries.append(query)
            await self.gates[query].wait()
            return await super().search(query, *sources_and_freshness)

    discovery = GatedDiscovery()
    deps = serve(discovery=discovery)
    first, *others = (
        Operation("search", {"query": query}, 4) for query in discovery.gates
    )

    async def exercise():
        running = [asyncio.create_task(_over_rest(first))]
        running += [asyncio.create_task(_over_mcp(search)) for search in others[:3]]
        await asyncio.sleep(1)
        fifth = asyncio.create_task(_over_mcp(others[3]))
        await asyncio.sleep(10)
        assert not fifth.done(), fifth.result()
        assert deps.admission.active_searches == 4
        assert "question 5" not in discovery.queries

        discovery.gates["question 1"].set()
        await running[0]
        await asyncio.sleep(1)
        assert discovery.queries[4:] == ["question 5"]

        for gate in discovery.gates.values():
            gate.set()
        return await asyncio.gather(*running, fifth)

    answers, _ = run_in_virtual_time(exercise)

    assert [answer["query"] for answer in answers] == list(discovery.gates)
    assert all(answer["passages"] for answer in answers)
    assert deps.admission.active_searches == 0


def test_time_spent_waiting_for_a_slot_does_not_shorten_the_route_time(serve):
    work_s = 40

    class SlowExtractor(fakes.FakeExtractor):
        async def fetch(self, urls, capabilities, include_raw_html, options):
            await asyncio.sleep(work_s)
            return await super().fetch(urls, capabilities, include_raw_html, options)

    fetch = next(operation for operation in OPERATIONS if operation.route == "fetch")
    policy = ResourcePolicy(max_inflight_fetches=fetch.slots)
    assert SHIPPED_ADMISSION_WAIT_S - 1 + work_s > policy.fetch_route_deadline_s

    async def exercise():
        async with OccupiedSlots(
            serve(extractor=SlowExtractor(), resource_policy=policy), fetch
        ) as occupied:
            request = asyncio.create_task(_over_rest(fetch))
            await asyncio.sleep(SHIPPED_ADMISSION_WAIT_S - 1)
            assert not request.done(), request.result()
            await occupied.release_one()
            return await request

    body, _ = run_in_virtual_time(exercise)

    assert [result["outcome"] for result in body["results"]] == ["content"]


def test_waiting_requests_run_in_arrival_order_without_the_callers_that_left():
    admission = RuntimeAdmission(ResourcePolicy(max_inflight_searches=1))
    served = []

    async def search(name: str) -> None:
        async with admission.search_slot():
            served.append(name)

    async def exercise():
        async with admission.search_slot():
            waiting = {name: asyncio.create_task(search(name)) for name in ("a", "b", "c")}
            await asyncio.sleep(SHIPPED_ADMISSION_WAIT_S / 2)
            waiting["a"].cancel()
        return await asyncio.gather(*waiting.values(), return_exceptions=True)

    outcomes, _ = run_in_virtual_time(exercise)

    assert isinstance(outcomes[0], asyncio.CancelledError)
    assert outcomes[1:] == [None, None]
    assert served == ["b", "c"]
    assert admission.active_searches == 0
