"""Tiny periodic-job runner for trending refresh (FR-31) and seen-post purge."""
from __future__ import annotations

import logging
import threading
from typing import Callable

logger = logging.getLogger(__name__)


class PeriodicJob:
    def __init__(self, name: str, interval_seconds: float, fn: Callable[[], None],
                 run_immediately: bool = True) -> None:
        self._name, self._interval, self._fn = name, interval_seconds, fn
        self._run_immediately = run_immediately
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name=f"job-{self._name}", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout)

    def _loop(self) -> None:
        if not self._run_immediately and self._stop.wait(self._interval):
            return
        while not self._stop.is_set():
            try:
                self._fn()
            except Exception:  # noqa: BLE001 - a failed run must not kill the loop (NFR-07)
                logger.exception("periodic job %s failed", self._name)
            if self._stop.wait(self._interval):
                return
