from __future__ import annotations

import logging
import queue
import threading

from mylob.domain.model.events import PostInteractedEvent
from .observers import FeedObserver

logger = logging.getLogger(__name__)
_STOP = object()


class EventBus:
    """Publisher. publish() only enqueues (FR-26); a worker thread dispatches to
    observers in subscription order, retrying each up to `max_attempts` times.

    synchronous=True dispatches inline (deterministic unit tests, scripts).
    """

    def __init__(self, *, synchronous: bool = False, max_attempts: int = 3, queue_size: int = 10_000) -> None:
        self._observers: list[FeedObserver] = []
        self._lock = threading.Lock()
        self._synchronous = synchronous
        self._max_attempts = max_attempts
        self._queue: queue.Queue = queue.Queue(maxsize=queue_size)
        self._thread: threading.Thread | None = None

    def subscribe(self, observer: FeedObserver) -> None:
        with self._lock:
            if observer not in self._observers:
                self._observers.append(observer)

    def unsubscribe(self, observer: FeedObserver) -> None:
        with self._lock:
            if observer in self._observers:
                self._observers.remove(observer)

    def publish(self, event: PostInteractedEvent) -> None:
        if self._synchronous:
            self._dispatch(event)
            return
        try:
            self._queue.put_nowait(event)
        except queue.Full:  # never block or fail the request path
            logger.warning("event queue full; dropping %s", event)

    def start(self) -> None:
        if self._synchronous or (self._thread and self._thread.is_alive()):
            return
        self._thread = threading.Thread(target=self._run, name="mylob-event-bus", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        if self._thread and self._thread.is_alive():
            self._queue.put(_STOP)
            self._thread.join(timeout)

    def drain(self) -> None:
        """Block until every queued event has been dispatched (tests, shutdown)."""
        self._queue.join()

    def _run(self) -> None:
        while True:
            item = self._queue.get()
            try:
                if item is _STOP:
                    return
                self._dispatch(item)
            finally:
                self._queue.task_done()

    def _dispatch(self, event: PostInteractedEvent) -> None:
        with self._lock:
            observers = list(self._observers)
        for observer in observers:
            if not self._deliver(observer, event) and observer.critical:
                logger.error("critical observer %s failed; aborting dispatch of %s",
                             type(observer).__name__, event)
                return

    def _deliver(self, observer: FeedObserver, event: PostInteractedEvent) -> bool:
        for attempt in range(1, self._max_attempts + 1):
            try:
                if observer.interested_in(event):
                    observer.handle(event)
                return True
            except Exception:  # noqa: BLE001 - observers must never break the bus
                logger.exception("observer %s failed (attempt %d/%d)",
                                 type(observer).__name__, attempt, self._max_attempts)
        return False
