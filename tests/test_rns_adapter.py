"""Adapter bounds, marshalling, retry expiry and lifecycle; no RNS import."""

import os
import threading
import time
import unittest

from wawet.geo import Position
from wawet.protocol import ProtocolError, RoadEvent, decode, encode
from wawet.rns_adapter import RnsTransportAdapter
from wawet.security import (
    KeyPair,
    KeyRegistry,
    decode_signed,
    encode_signed,
    sign_event,
    signature_valid,
)
from wawet.vehicle import Identity, Vehicle


class FakeClock:
    def __init__(self, now: int = 1000) -> None:
        self.now = now

    def __call__(self) -> int:
        return self.now


class FakeBackend:
    """RNS-shaped seam double; records sends and replays deliveries."""

    def __init__(self) -> None:
        self.handler = None
        self.sent: list[bytes] = []
        self.failures = 0
        self.close_count = 0
        self._lock = threading.Lock()

    def set_packet_handler(self, handler):
        self.handler = handler

    def send(self, payload: bytes) -> None:
        with self._lock:
            if self.failures > 0:
                self.failures -= 1
                raise OSError("backend outage")
            self.sent.append(bytes(payload))

    def close(self) -> None:
        self.close_count += 1

    def deliver(self, frame: bytes) -> None:
        assert self.handler is not None
        self.handler(frame)


def wait_until(predicate, timeout: float = 2.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return bool(predicate())


class MarshallingTests(unittest.TestCase):
    def test_callbacks_serialize_onto_one_application_thread(self):
        backend = FakeBackend()
        adapter = RnsTransportAdapter(backend, clock=FakeClock(), capacity=256)
        records: list[tuple[int, bytes, object]] = []
        adapter.subscribe(
            lambda frame, delivery: records.append((threading.get_ident(), frame, delivery))
        )

        def deliver_batch(seed: int) -> None:
            for index in range(20):
                backend.deliver(bytes([seed, index]))

        threads = [threading.Thread(target=deliver_batch, args=(seed,)) for seed in range(3)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertTrue(wait_until(lambda: len(records) == 60))
        self.assertEqual(len(records), 60)
        idents = {ident for ident, _, _ in records}
        self.assertEqual(len(idents), 1)
        self.assertNotIn(threading.get_ident(), idents)
        self.assertEqual(adapter.stats()["capacity_dropped"], 0)
        for seed in range(3):
            frames = [frame for ident, frame, _ in records if frame[0] == seed]
            self.assertEqual([frame[1] for frame in frames], list(range(20)))
        for _, _, delivery in records:
            self.assertEqual(delivery.medium, "rns")
            self.assertFalse(delivery.authenticated)
            self.assertEqual(delivery.received_at, 1000)
        adapter.close()

    def test_inbox_overflow_drops_and_recovers_after_drain(self):
        backend = FakeBackend()
        adapter = RnsTransportAdapter(backend, clock=FakeClock(), capacity=2)
        for index in range(5):
            backend.deliver(bytes([index]))
        self.assertEqual(adapter.stats()["capacity_dropped"], 3)
        received: list[bytes] = []
        adapter.subscribe(lambda frame, delivery: received.append(frame))
        self.assertTrue(wait_until(lambda: len(received) == 2))
        self.assertEqual(received, [bytes([0]), bytes([1])])
        self.assertEqual(adapter.stats()["capacity_dropped"], 3)
        adapter.close()

    def test_malformed_backend_frames_are_counted_not_raised(self):
        backend = FakeBackend()
        adapter = RnsTransportAdapter(backend, clock=FakeClock())
        received: list[bytes] = []
        adapter.subscribe(lambda frame, delivery: received.append(frame))
        backend.deliver("not bytes")
        backend.deliver(b"good")
        self.assertTrue(wait_until(lambda: len(received) == 1))
        self.assertEqual(received, [b"good"])
        self.assertEqual(adapter.stats()["malformed"], 1)
        adapter.close()

    def test_receiver_errors_do_not_kill_dispatch(self):
        backend = FakeBackend()
        adapter = RnsTransportAdapter(backend, clock=FakeClock())
        seen: list[bytes] = []

        def receiver(frame, delivery):
            seen.append(frame)
            if frame == b"bad":
                raise ValueError("receiver bug")

        adapter.subscribe(receiver)
        backend.deliver(b"bad")
        backend.deliver(b"good")
        self.assertTrue(wait_until(lambda: len(seen) == 2))
        self.assertEqual(seen, [b"bad", b"good"])
        stats = adapter.stats()
        self.assertEqual(stats["receiver_errors"], 1)
        self.assertEqual(stats["delivered"], 1)
        adapter.close()


class SendRetryTests(unittest.TestCase):
    def test_send_validates_payload_size_and_type(self):
        backend = FakeBackend()
        adapter = RnsTransportAdapter(backend, clock=FakeClock(), max_payload=8)
        with self.assertRaises(ValueError):
            adapter.send(b"x" * 9)
        with self.assertRaises(ValueError):
            adapter.send("text")
        adapter.send(b"12345678")
        self.assertEqual(backend.sent, [b"12345678"])
        adapter.close()

    def test_failed_send_retains_frame_in_bounded_retry_queue(self):
        backend = FakeBackend()
        adapter = RnsTransportAdapter(backend, clock=FakeClock(), retry_capacity=2)
        backend.failures = 3
        for index in range(3):
            with self.assertRaises(OSError):
                adapter.send(bytes([index]))
        stats = adapter.stats()
        self.assertEqual(stats["send_failed"], 3)
        self.assertEqual(stats["retry_queued"], 2)
        self.assertEqual(stats["retry_full_dropped"], 1)
        self.assertEqual(backend.sent, [])
        adapter.close()
        self.assertEqual(adapter.stats()["retry_discarded_on_close"], 2)

    def test_retry_resends_identical_bytes_preserving_expiry(self):
        clock = FakeClock(1000)
        backend = FakeBackend()
        adapter = RnsTransportAdapter(backend, clock=clock)
        event = RoadEvent(b"e" * 16, 1, 5220000, 90000, 0, 1000)
        frame = encode(event)
        backend.failures = 1
        with self.assertRaises(OSError):
            adapter.send(frame)
        clock.now = 1500
        self.assertEqual(adapter.resend_pending(), 1)
        self.assertEqual(backend.sent, [frame])
        resent = decode(backend.sent[0])
        self.assertEqual(resent.created_at, 1000)
        self.assertEqual(resent.expires_at, 1900)
        self.assertEqual(adapter.stats()["retry_sent"], 1)
        adapter.close()

    def test_retry_drops_expired_frames_when_expiry_injected(self):
        clock = FakeClock(1000)
        backend = FakeBackend()
        adapter = RnsTransportAdapter(
            backend, clock=clock, frame_expiry=lambda payload: decode(payload).expires_at
        )
        stale = RoadEvent(b"s" * 16, 1, 5220000, 90000, 0, 1000, ttl_seconds=10)
        fresh = RoadEvent(b"f" * 16, 1, 5220000, 90000, 0, 1000)
        backend.failures = 2
        with self.assertRaises(OSError):
            adapter.send(encode(stale))
        with self.assertRaises(OSError):
            adapter.send(encode(fresh))
        clock.now = 1011
        self.assertEqual(adapter.resend_pending(), 1)
        self.assertEqual(backend.sent, [encode(fresh)])
        stats = adapter.stats()
        self.assertEqual(stats["retry_expired_dropped"], 1)
        self.assertEqual(stats["retry_sent"], 1)
        adapter.close()

    def test_retry_failure_requeues_and_stops(self):
        backend = FakeBackend()
        adapter = RnsTransportAdapter(backend, clock=FakeClock())
        backend.failures = 2
        with self.assertRaises(OSError):
            adapter.send(b"payload")
        self.assertEqual(adapter.resend_pending(), 0)
        self.assertEqual(adapter.stats()["retry_still_failed"], 1)
        backend.failures = 0
        self.assertEqual(adapter.resend_pending(), 1)
        self.assertEqual(backend.sent, [b"payload"])
        adapter.close()

    def test_expiry_checker_errors_treat_the_frame_as_unknown(self):
        backend = FakeBackend()

        def exploding_expiry(payload: bytes) -> int | None:
            if payload == b"weird":
                raise ProtocolError("not a v1 frame")
            return None

        adapter = RnsTransportAdapter(backend, clock=FakeClock(), frame_expiry=exploding_expiry)
        backend.failures = 1
        with self.assertRaises(OSError):
            adapter.send(b"weird")
        self.assertEqual(adapter.resend_pending(), 1)
        self.assertEqual(backend.sent, [b"weird"])
        self.assertEqual(adapter.stats()["retry_expired_dropped"], 0)
        adapter.close()


class KeyLifecycleTests(unittest.TestCase):
    def test_signed_frames_survive_rotation_and_retirement_unchanged(self):
        backend = FakeBackend()
        adapter = RnsTransportAdapter(backend, clock=FakeClock(), capacity=16)
        registry = KeyRegistry()
        key = KeyPair.new()
        registry.pin(key.key_id, key.secret)
        received: list[bytes] = []
        adapter.subscribe(lambda frame, delivery: received.append(frame))
        event = RoadEvent(b"k" * 16, 1, 5220000, 90000, 0, 1000)
        first = encode_signed(sign_event(event, key))
        adapter.send(first)
        rotated = KeyPair.from_pinned(key.key_id, os.urandom(32))
        registry.rotate(key.key_id, rotated.secret)
        second = encode_signed(sign_event(event, rotated))
        adapter.send(second)
        self.assertEqual(backend.sent, [first, second])
        self.assertTrue(signature_valid(decode_signed(second), registry))
        self.assertFalse(signature_valid(decode_signed(first), registry))
        registry.retire(key.key_id)
        self.assertFalse(signature_valid(decode_signed(second), registry))
        for frame in (first, second):
            backend.deliver(frame)
        self.assertTrue(wait_until(lambda: len(received) == 2))
        self.assertEqual(received, [first, second])
        adapter.close()


class LifecycleTests(unittest.TestCase):
    def test_close_is_idempotent_and_blocks_later_use(self):
        backend = FakeBackend()
        adapter = RnsTransportAdapter(backend, clock=FakeClock())
        adapter.subscribe(lambda frame, delivery: None)
        backend.deliver(b"frame")
        self.assertTrue(wait_until(lambda: adapter.stats()["delivered"] == 1))
        adapter.close()
        adapter.close()
        self.assertEqual(backend.close_count, 1)
        self.assertEqual(adapter.stats()["dispatcher_stopped"], 1)
        with self.assertRaises(RuntimeError):
            adapter.send(b"x")
        with self.assertRaises(RuntimeError):
            adapter.subscribe(lambda frame, delivery: None)
        with self.assertRaises(RuntimeError):
            adapter.resend_pending()

    def test_close_discards_pending_and_retained_frames(self):
        backend = FakeBackend()
        adapter = RnsTransportAdapter(backend, clock=FakeClock(), capacity=4, retry_capacity=4)
        backend.deliver(bytes([1]))
        backend.deliver(bytes([2]))
        backend.failures = 1
        with self.assertRaises(OSError):
            adapter.send(b"retained")
        adapter.close()
        stats = adapter.stats()
        self.assertEqual(stats["discarded_on_close"], 2)
        self.assertEqual(stats["retry_discarded_on_close"], 1)

    def test_shutdown_with_blocked_receiver_is_bounded(self):
        backend = FakeBackend()
        adapter = RnsTransportAdapter(backend, clock=FakeClock(), shutdown_timeout=0.2)
        release = threading.Event()
        entered = threading.Event()

        def blocking_receiver(frame, delivery):
            entered.set()
            release.wait(5)

        adapter.subscribe(blocking_receiver)
        backend.deliver(b"stuck")
        self.assertTrue(entered.wait(2))
        started = time.monotonic()
        adapter.close()
        elapsed = time.monotonic() - started
        self.assertLess(elapsed, 1.5)
        self.assertEqual(adapter.stats()["dispatcher_stopped"], 0)
        self.assertEqual(backend.close_count, 1)
        release.set()


class RecoveryTests(unittest.TestCase):
    def test_adapter_recovers_after_backend_outage(self):
        backend = FakeBackend()
        adapter = RnsTransportAdapter(backend, clock=FakeClock())
        seen: list[bytes] = []
        adapter.subscribe(lambda frame, delivery: seen.append(frame))
        backend.failures = 1
        with self.assertRaises(OSError):
            adapter.send(b"lost")
        backend.failures = 0
        self.assertEqual(adapter.resend_pending(), 1)
        self.assertEqual(backend.sent, [b"lost"])
        backend.deliver(b"inbound")
        self.assertTrue(wait_until(lambda: len(seen) == 1))
        self.assertEqual(seen, [b"inbound"])
        adapter.close()


class VehicleIntegrationTests(unittest.TestCase):
    def test_vehicle_reports_and_alerts_over_adapter_loopback(self):
        backend = FakeBackend()
        clock = FakeClock(1000)
        adapter = RnsTransportAdapter(backend, clock=clock, capacity=16)
        vehicle = Vehicle(Identity(b"a" * 16), Position(52.2, 0.9, 0), adapter, clock)
        vehicle.report(event_id=b"v" * 16)
        self.assertEqual(len(backend.sent), 1)
        self.assertEqual(decode(backend.sent[0]).event_id, b"v" * 16)
        backend.deliver(backend.sent[0])
        self.assertTrue(wait_until(lambda: vehicle.metrics["received"] == 1))
        self.assertEqual(vehicle.metrics["unauthenticated"], 1)
        self.assertEqual(len(vehicle.alerts()), 1)
        vehicle.close()
        self.assertEqual(backend.close_count, 1)


if __name__ == "__main__":
    unittest.main()
