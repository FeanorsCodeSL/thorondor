import asyncio
import selectors
from collections.abc import Awaitable, Callable
from typing import Any


class VirtualTimeLoop(asyncio.SelectorEventLoop):
    def __init__(self) -> None:
        selector = selectors.DefaultSelector()
        super().__init__(selector)
        self._now = 0.0
        self._poll = selector.select
        selector.select = self._advance_to_next_timer

    def _advance_to_next_timer(self, timeout: float | None = None) -> list:
        if timeout is None:
            raise RuntimeError("every task waits for something that never happens")
        self._now += max(timeout, 0)
        return self._poll(0)

    def time(self) -> float:
        return self._now


def run_in_virtual_time(exercise: Callable[[], Awaitable[Any]]) -> Any:
    return asyncio.run(exercise(), loop_factory=VirtualTimeLoop)
