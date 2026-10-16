"""Explicit local pressure measurements, not a timing assertion or HA/Pi benchmark.

Run from the V3 worktree: .venv-v3/bin/python -m tests.v3.benchmark_incremental_overflow
"""

from statistics import median
from time import perf_counter
from unittest.mock import patch

from custom_components.heima.v3.runtime.queue_loss import StreamQueueLoss
from tests.v3.runtime.test_fact_retry_queue import RESERVE, item, queue


def main():
    q = queue(32 * 1024 * 1024)
    n = 1
    while True:
        incoming = item(n, kind="event", text=0)
        if q.accounted_bytes + incoming.byte_size > q.capacity_bytes:
            break
        q.admit(incoming)
        n += 1
    print("pending", len(q.pending_orders), "accounted_bytes", q.accounted_bytes)
    timings = []
    for offset in range(30):
        incoming = item(n + offset, kind="event", text=0)
        start = perf_counter()
        q.admit(incoming)
        timings.append(1000 * (perf_counter() - start))
    print("pressure_ms", "median", median(timings), "max", max(timings))
    q.publish_capacity(RESERVE)
    incoming = item(n + 30, kind="event", text=0)
    # Instrument separately: mocking overhead is not part of mass-drop timing.
    start = perf_counter()
    result = q.admit(incoming)
    print("mass_drop_ms", 1000 * (perf_counter() - start), "discarded", len(result.discarded))
    print("after_mass_drop", "pending", len(q.pending_orders), "accounted", q.accounted_bytes)
    q = queue(RESERVE + 3000)
    for n in range(1, 5):
        q.admit(item(n, kind="event", text=0))
    q.publish_capacity(RESERVE + 500)
    with patch.object(
        StreamQueueLoss, "projection", autospec=True, side_effect=StreamQueueLoss.projection
    ) as calls:
        q.admit(item(5, kind="event", text=0))
    print("marker_projections_small_mass_drop", calls.call_count)


if __name__ == "__main__":
    main()
