import asyncio
import selectors
import time
from collections.abc import Awaitable, Callable
from typing import TypeVar

import anyio
import pytest

Result = TypeVar("Result")
REAL_THREAD_POLL_S = 1.0


class VirtualClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class _TimeSkippingSelector(selectors.DefaultSelector):
    def __init__(self, clock: VirtualClock) -> None:
        super().__init__()
        self._clock = clock
        self.running_threads = 0

    def select(self, timeout: float | None = None):
        events = super().select(0)
        if events or timeout == 0:
            return events
        if self.running_threads:
            return super().select(REAL_THREAD_POLL_S)
        if timeout is None:
            raise RuntimeError("every task waits and no timer is pending")
        self._clock.now += timeout
        return events


class _TimeSkippingLoop(asyncio.SelectorEventLoop):
    def __init__(self, clock: VirtualClock) -> None:
        self._time_skipping_selector = _TimeSkippingSelector(clock)
        super().__init__(self._time_skipping_selector)

    def run_in_executor(self, executor, func, *args):
        future = super().run_in_executor(executor, func, *args)
        self._time_skipping_selector.running_threads += 1
        future.add_done_callback(self._thread_ended)
        return future

    async def shutdown_default_executor(self, timeout: float | None = None) -> None:
        self._time_skipping_selector.running_threads += 1
        try:
            await super().shutdown_default_executor(timeout)
        finally:
            self._thread_ended()

    def _thread_ended(self, _future: asyncio.Future | None = None) -> None:
        self._time_skipping_selector.running_threads -= 1


def run_in_virtual_time(
    function: Callable[..., Awaitable[Result]],
    *args: object,
) -> tuple[Result, float]:
    clock = VirtualClock()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(time, "monotonic", clock)
        patch.setattr(time, "perf_counter", clock)
        result = anyio.run(
            function,
            *args,
            backend_options={"loop_factory": lambda: _TimeSkippingLoop(clock)},
        )
    return result, clock.now
