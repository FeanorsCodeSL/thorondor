import asyncio
import selectors
import time
from collections.abc import Awaitable, Callable
from typing import TypeVar

import anyio
import pytest

Result = TypeVar("Result")


class VirtualClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class _TimeSkippingSelector(selectors.DefaultSelector):
    def __init__(self, clock: VirtualClock) -> None:
        super().__init__()
        self._clock = clock

    def select(self, timeout: float | None = None):
        events = super().select(0)
        if events or timeout == 0:
            return events
        if timeout is None:
            raise RuntimeError("every task waits and no timer is pending")
        self._clock.now += timeout
        return events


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
            backend_options={
                "loop_factory": lambda: asyncio.SelectorEventLoop(
                    _TimeSkippingSelector(clock)
                )
            },
        )
    return result, clock.now
