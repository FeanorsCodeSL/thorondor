import asyncio
import selectors


class _InstantSelector(selectors.DefaultSelector):
    def __init__(self):
        super().__init__()
        self.now = 0.0

    def select(self, timeout=None):
        events = super().select(0)
        if not events and timeout is None:
            raise RuntimeError("every task waits for an event that nothing will set")
        if not events:
            self.now += timeout
        return events


class _VirtualTimeLoop(asyncio.SelectorEventLoop):
    def __init__(self):
        self._instant_selector = _InstantSelector()
        super().__init__(self._instant_selector)

    def time(self):
        return self._instant_selector.now


def run_in_virtual_time(coroutine):
    async def measured():
        loop = asyncio.get_running_loop()
        started = loop.time()
        result = await coroutine
        return result, loop.time() - started

    with asyncio.Runner(loop_factory=_VirtualTimeLoop) as runner:
        return runner.run(measured())
