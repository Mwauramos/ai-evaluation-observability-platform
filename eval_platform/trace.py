from contextlib import contextmanager
from time import perf_counter_ns
from uuid import uuid4


class Trace:
    """Store operation metadata and sizes. Never persist free-form payloads or exception strings."""
    def __init__(self):
        self.id = uuid4().hex
        self.entries = []
        self.stack = []
        self.started = perf_counter_ns()

    @contextmanager
    def span(self, operation, *, input_size=None, retries=0):
        started = perf_counter_ns()
        item = dict(id=uuid4().hex, trace_id=self.id, parent=self.stack[-1] if self.stack else None,
                    operation=operation, offset_ms=(started - self.started) / 1e6,
                    input_size=input_size, output_size=None, retries=retries, error=None, status="ok")
        self.stack.append(item["id"])
        self.entries.append(item)
        try:
            yield item
        except Exception as exc:
            item.update(status="error", error=type(exc).__name__)
            raise
        finally:
            item["ms"] = (perf_counter_ns() - started) / 1e6
            self.stack.pop()
