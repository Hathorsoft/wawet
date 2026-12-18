"""Production Reticulum application adapter behind one backend seam.

Callbacks arriving on any RNS thread are marshalled onto a single application
thread through a bounded inbox; outbound failures are retained in a bounded
retry queue; retries re-send the original frame bytes, so a retry can never
re-stamp an event's creation time or expiry. RNS itself is never imported
here: the packet backend is the single justified integration point, keeping
this module testable without the optional RNS dependency and letting the
pinned spike wiring (tools/rns_authenticated_spike.py) plug into the seam.
Delivery metadata stays conservative: ``authenticated`` defaults to False and
never means report truth.
"""

import queue
import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Protocol

from wawet.transport import Delivery, Receiver


def _wall_clock() -> int:
    return int(time.time())


class PacketBackend(Protocol):
    """RNS-shaped seam: receive-handler registration, byte send, shutdown.

    The real Reticulum stack is optional and lazily imported by wiring code
    outside this package; tests inject a double instead.
    """

    def set_packet_handler(self, handler: Callable[[bytes], None]) -> None: ...
    def send(self, payload: bytes) -> None: ...
    def close(self) -> None: ...


class RnsTransportAdapter:
    """``EventTransport`` over an injected backend with marshalled callbacks.

    ``subscribe`` starts one dispatcher thread: every receiver call happens
    on that thread in delivery order, and a raising receiver is counted and
    skipped instead of killing dispatch. ``send`` validates the payload, then
    hands it to the backend; a backend failure retains the frame in a bounded
    retry queue and re-raises. ``resend_pending`` re-sends retained frames
    byte-identically (preserving creation time and expiry), dropping frames
    whose injected ``frame_expiry`` has already passed. ``close`` is
    idempotent, drains pending state, stops the dispatcher within
    ``shutdown_timeout`` and closes the backend. Counters are exposed by
    ``stats()`` as low-cardinality integers.
    """

    def __init__(
        self,
        backend: PacketBackend,
        *,
        clock: Callable[[], int] | None = None,
        capacity: int = 8,
        retry_capacity: int = 8,
        max_payload: int = 512,
        shutdown_timeout: float = 1.0,
        frame_expiry: Callable[[bytes], int | None] | None = None,
    ) -> None:
        if type(capacity) is not int or capacity < 1:
            raise ValueError("capacity must be a positive integer")
        if type(retry_capacity) is not int or retry_capacity < 1:
            raise ValueError("retry_capacity must be a positive integer")
        if type(max_payload) is not int or max_payload < 1:
            raise ValueError("max_payload must be a positive integer")
        if shutdown_timeout <= 0:
            raise ValueError("shutdown_timeout must be positive")
        self._backend = backend
        self._clock = clock if clock is not None else _wall_clock
        self._retry_capacity = retry_capacity
        self._max_payload = max_payload
        self._shutdown_timeout = shutdown_timeout
        self._frame_expiry = frame_expiry
        self._inbox: queue.Queue[bytes] = queue.Queue(maxsize=capacity)
        self._retry: deque[bytes] = deque()
        self._receiver: Receiver | None = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._closed = False
        self._stats: dict[str, int] = {
            "delivered": 0,
            "capacity_dropped": 0,
            "malformed": 0,
            "receiver_errors": 0,
            "send_failed": 0,
            "retry_queued": 0,
            "retry_full_dropped": 0,
            "retry_sent": 0,
            "retry_still_failed": 0,
            "retry_expired_dropped": 0,
            "discarded_on_close": 0,
            "retry_discarded_on_close": 0,
            "dispatcher_stopped": 0,
        }
        backend.set_packet_handler(self._on_backend_packet)

    def subscribe(self, receiver: Receiver) -> None:
        self._require_open()
        self._receiver = receiver
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(
                    target=self._dispatch, name="wawet-adapter", daemon=True
                )
                self._thread.start()

    def send(self, payload: bytes) -> None:
        self._require_open()
        if type(payload) is not bytes or len(payload) > self._max_payload:
            raise ValueError(f"transport requires at most {self._max_payload} bytes")
        try:
            self._backend.send(payload)
        except Exception:
            self._retain_for_retry(payload)
            raise

    def resend_pending(self) -> int:
        """Re-send retained frames byte-identically; return how many went out."""
        self._require_open()
        sent = 0
        while True:
            with self._lock:
                if not self._retry:
                    break
                payload = self._retry.popleft()
            expires_at = self._expiry_of(payload)
            if expires_at is not None and self._clock() >= expires_at:
                with self._lock:
                    self._stats["retry_expired_dropped"] += 1
                continue
            try:
                self._backend.send(payload)
            except Exception:
                with self._lock:
                    self._retry.appendleft(payload)
                    self._stats["retry_still_failed"] += 1
                break
            sent += 1
            with self._lock:
                self._stats["retry_sent"] += 1
        return sent

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
        self._stop.set()
        thread = self._thread
        if thread is not None:
            thread.join(self._shutdown_timeout)
        with self._lock:
            self._stats["dispatcher_stopped"] = 1 if thread is None or not thread.is_alive() else 0
            while True:
                try:
                    self._inbox.get_nowait()
                except queue.Empty:
                    break
                self._stats["discarded_on_close"] += 1
            self._stats["retry_discarded_on_close"] += len(self._retry)
            self._retry.clear()
        self._backend.close()

    def stats(self) -> dict[str, int]:
        with self._lock:
            return dict(self._stats)

    def _require_open(self) -> None:
        if self._closed:
            raise RuntimeError("transport is closed")

    def _on_backend_packet(self, data: bytes) -> None:
        """Runs on the RNS thread: never block, never raise into the stack."""
        try:
            frame = bytes(data)
        except Exception:
            with self._lock:
                self._stats["malformed"] += 1
            return
        try:
            self._inbox.put_nowait(frame)
        except queue.Full:
            with self._lock:
                self._stats["capacity_dropped"] += 1

    def _dispatch(self) -> None:
        while not self._stop.is_set():
            try:
                frame = self._inbox.get(timeout=0.05)
            except queue.Empty:
                continue
            if self._closed:
                with self._lock:
                    self._stats["discarded_on_close"] += 1
                continue
            receiver = self._receiver
            if receiver is None:
                continue
            try:
                receiver(frame, Delivery(self._clock(), "rns"))
            except Exception:
                with self._lock:
                    self._stats["receiver_errors"] += 1
            else:
                with self._lock:
                    self._stats["delivered"] += 1

    def _retain_for_retry(self, payload: bytes) -> None:
        with self._lock:
            self._stats["send_failed"] += 1
            if len(self._retry) < self._retry_capacity:
                self._retry.append(payload)
                self._stats["retry_queued"] += 1
            else:
                self._stats["retry_full_dropped"] += 1

    def _expiry_of(self, payload: bytes) -> int | None:
        if self._frame_expiry is None:
            return None
        try:
            return self._frame_expiry(payload)
        except Exception:
            return None
