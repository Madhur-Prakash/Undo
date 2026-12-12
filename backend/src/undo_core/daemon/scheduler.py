"""Tiny periodic job scheduler; intervals are re-read every cycle so settings apply live.

Jobs run in lanes, one thread per lane. Long storage jobs (a full verify can take hours on a big
store) use the ``storage`` lane, so they never hold up maintenance, automatic snapshots,
checkpoints or the heartbeat. Jobs within a lane still run one at a time, so a garbage
collection never runs during a verify.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from undo_core.daemon.health import HealthState
from undo_core.utils.logging import get_logger

log = get_logger(__name__)


@dataclass
class Job:
    name: str
    interval: Callable[[], float]  # seconds; <= 0 disables the job
    fn: Callable[[], object]
    next_run: float
    lane: str = "main"


class Scheduler:
    def __init__(self, health: HealthState) -> None:
        self.health = health
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._threads: list[threading.Thread] = []

    def add(
        self,
        name: str,
        interval: Callable[[], float],
        fn: Callable[[], object],
        *,
        initial_delay: float | None = None,
        lane: str = "main",
    ) -> None:
        delay = interval() if initial_delay is None else initial_delay
        with self._lock:
            self._jobs[name] = Job(name, interval, fn, time.monotonic() + max(delay, 0), lane)

    def run_soon(self, name: str) -> None:
        with self._lock:
            if name in self._jobs:
                self._jobs[name].next_run = 0
        self._wake.set()

    def start(self) -> None:
        with self._lock:
            lanes = sorted({j.lane for j in self._jobs.values()} | {"main"})
        for lane in lanes:
            name = "undo-scheduler" if lane == "main" else f"undo-scheduler-{lane}"
            thread = threading.Thread(target=self._loop, args=(lane,), name=name, daemon=True)
            self._threads.append(thread)
            thread.start()

    def stop(self, timeout: float = 30.0) -> None:
        self._stop.set()
        self._wake.set()
        deadline = time.monotonic() + timeout
        for thread in self._threads:
            thread.join(max(deadline - time.monotonic(), 0.1))

    def _loop(self, lane: str = "main") -> None:
        while not self._stop.is_set():
            now = time.monotonic()
            with self._lock:
                due = [
                    j
                    for j in self._jobs.values()
                    if j.lane == lane and j.next_run <= now and j.interval() > 0
                ]
            for job in due:
                if self._stop.is_set():
                    return
                try:
                    job.fn()
                    self.health.job_ran(job.name, True)
                except Exception as exc:
                    log.exception("scheduled job failed", extra={"job": job.name})
                    self.health.job_ran(job.name, False, str(exc))
                    self.health.error(f"job {job.name} failed: {exc}")
                with self._lock:
                    job.next_run = time.monotonic() + max(job.interval(), 1.0)
            self._wake.wait(1.0)
            self._wake.clear()

    def describe(self) -> dict[str, dict[str, float]]:
        now = time.monotonic()
        with self._lock:
            return {
                j.name: {
                    "interval_seconds": j.interval(),
                    "next_run_in_seconds": round(max(j.next_run - now, 0), 1),
                }
                for j in self._jobs.values()
            }
