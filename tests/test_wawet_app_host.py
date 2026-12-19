"""Host-side tests for the Drive app core (``wawet_app.py``) under CPython.

The app core is pure Python (it imports only ``wawet_proto``/``wawet_sec`` and
takes radio/clock/location injected), so unlike the bearer tests it needs no
machine/lora stubs - just a fake bearer, a controllable clock and a location
stub. These tests exercise the ingest guards (rate limit, expiry, future,
duplicate, capacity), the v2 authentication reject path, and the D03 report
withholding, mirroring ``packages/wawet/vehicle.py``.
"""

import os
import sys
import unittest

_FIRMWARE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "devices",
    "drive",
    "firmware",
)


def _load():
    """Import the firmware app modules (pure Python; no board stubs needed)."""
    added = _FIRMWARE not in sys.path
    if added:
        sys.path.insert(0, _FIRMWARE)
    try:
        import wawet_app
        import wawet_proto
        import wawet_sec
    finally:
        if added:
            sys.path.remove(_FIRMWARE)
    return wawet_app, wawet_proto, wawet_sec


class FakeRadio:
    """Queue-backed stand-in for the SX1262 bearer."""

    def __init__(self):
        self.queued = []
        self.sent = []
        self.closed = False

    def poll(self):
        if self.queued:
            return self.queued.pop(0)
        return None

    def send(self, payload):
        self.sent.append(bytes(payload))

    def close(self):
        self.closed = True


class FaultyRadio:
    """Bearer whose first ``poll()`` raises a transient fault, then serves frames."""

    def __init__(self, frames, faults=1):
        self._frames = list(frames)
        self._faults = faults
        self.sent = []
        self.closed = False

    def poll(self):
        if self._faults > 0:
            self._faults -= 1
            raise RuntimeError("transient bearer fault")
        return self._frames.pop(0) if self._frames else None

    def send(self, payload):
        self.sent.append(bytes(payload))

    def close(self):
        self.closed = True


class FixLocation:
    """Location seam stub returning a canned fix."""

    def __init__(self, fix):
        self._fix = fix

    def fix(self):
        return self._fix


class Clock:
    """Controllable Unix-time callable (seconds)."""

    def __init__(self, start=100000):
        self.now = start

    def __call__(self):
        return self.now


class DriveAppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app_mod, cls.proto, cls.sec = _load()

    def setUp(self):
        self.clock = Clock()
        # Deterministic test identity - function-local, low-entropy, never real.
        kid = bytes([0xA1]) * 16
        sec = bytes([0xB2]) * 32
        self.key = self.sec.KeyPair(kid, sec)
        self.registry = self.sec.KeyRegistry()
        self.registry.pin(self.key.key_id, self.key.secret)
        self.radio = FakeRadio()
        self.app = self.app_mod.DriveApp(
            radio=self.radio,
            registry=self.registry,
            key=self.key,
            clock=self.clock,
        )

    def _eid(self, n):
        return bytes([0xC0 + n]) * 16

    def _frame(
        self,
        event_id,
        category=1,
        lat=5150000,
        lon=0,
        heading=9000,
        created=None,
        ttl=900,
        radius=5000,
    ):
        if created is None:
            created = self.clock.now
        event = self.proto.RoadEvent(event_id, category, lat, lon, heading, created, ttl, radius)
        return self.sec.encode_signed(self.sec.sign_event(event, self.key))

    def _make_app(self, radio=None, **kwargs):
        if radio is None:
            radio = FakeRadio()
        return self.app_mod.DriveApp(
            radio=radio,
            registry=self.registry,
            key=self.key,
            clock=self.clock,
            **kwargs,
        )

    # --- ingest guards ---

    def test_valid_frame_is_stored(self):
        event = self.app.ingest(self._frame(self._eid(1)))
        self.assertIsNotNone(event)
        self.assertEqual(self.app.metrics.get("received"), 1)
        self.assertEqual(len(self.app.events), 1)

    def test_tampered_frame_is_rejected(self):
        raw = bytearray(self._frame(self._eid(1)))
        raw[-1] ^= 0xFF
        self.assertIsNone(self.app.ingest(bytes(raw)))
        self.assertEqual(self.app.metrics.get("unauthenticated"), 1)
        self.assertEqual(len(self.app.events), 0)

    def test_unknown_key_is_rejected(self):
        other = self.sec.KeyPair(bytes([0xD1]) * 16, bytes([0xD2]) * 32)
        event = self.proto.RoadEvent(self._eid(1), 1, 5150000, 0, 9000, self.clock.now, 900, 5000)
        frame = self.sec.encode_signed(self.sec.sign_event(event, other))
        self.assertIsNone(self.app.ingest(frame))
        self.assertEqual(self.app.metrics.get("unauthenticated"), 1)

    def test_expired_event_is_dropped(self):
        frame = self._frame(self._eid(1), created=self.clock.now - 2000, ttl=900)
        self.assertIsNone(self.app.ingest(frame))
        self.assertEqual(self.app.metrics.get("expired"), 1)

    def test_future_event_is_dropped(self):
        frame = self._frame(self._eid(1), created=self.clock.now + 100)
        self.assertIsNone(self.app.ingest(frame))
        self.assertEqual(self.app.metrics.get("future"), 1)

    def test_duplicate_is_counted(self):
        frame = self._frame(self._eid(1))
        self.app.ingest(frame)
        self.app.ingest(frame)
        self.assertEqual(self.app.metrics.get("received"), 1)
        self.assertEqual(self.app.metrics.get("duplicate"), 1)
        self.assertEqual(len(self.app.events), 1)

    def test_id_conflict_is_counted(self):
        self.app.ingest(self._frame(self._eid(1), lat=5150000))
        self.app.ingest(self._frame(self._eid(1), lat=5160000))
        self.assertEqual(self.app.metrics.get("received"), 1)
        self.assertEqual(self.app.metrics.get("id_conflict"), 1)

    def test_rate_limit_drops(self):
        app = self._make_app(receive_limit=2)
        app.ingest(self._frame(self._eid(1)))
        app.ingest(self._frame(self._eid(2)))
        app.ingest(self._frame(self._eid(3)))
        self.assertEqual(app.metrics.get("rate_limited"), 1)
        self.assertEqual(len(app.events), 2)

    def test_capacity_drops(self):
        app = self._make_app(capacity=2)
        app.ingest(self._frame(self._eid(1)))
        app.ingest(self._frame(self._eid(2)))
        app.ingest(self._frame(self._eid(3)))
        self.assertEqual(app.metrics.get("capacity_dropped"), 1)
        self.assertEqual(len(app.events), 2)

    def test_invalid_frame_is_counted(self):
        self.assertIsNone(self.app.ingest(b"not-a-frame"))
        self.assertEqual(self.app.metrics.get("invalid"), 1)

    # --- report path (D03) ---

    def test_report_with_fresh_fix_sends_signed_frame(self):
        app = self._make_app(location=FixLocation(self.app_mod.Fix(5150000, 0, 9000, fresh=True)))
        event = app.report(category=1)
        self.assertIsNotNone(event)
        self.assertEqual(app.metrics.get("sent"), 1)
        self.assertEqual(len(app.radio.sent), 1)
        signed = self.sec.decode_signed(app.radio.sent[0])
        self.assertTrue(self.sec.verify_signed(signed, self.registry))

    def test_report_without_fix_is_withheld(self):
        # Default NoLocation seam: no fix -> withheld, nothing sent.
        self.assertIsNone(self.app.report())
        self.assertEqual(self.app.metrics.get("report_withheld_no_fix"), 1)
        self.assertEqual(len(self.radio.sent), 0)

    def test_report_with_stale_fix_is_withheld(self):
        app = self._make_app(location=FixLocation(self.app_mod.Fix(5150000, 0, 9000, fresh=False)))
        self.assertIsNone(app.report())
        self.assertEqual(app.metrics.get("report_withheld_no_fix"), 1)
        self.assertEqual(len(app.radio.sent), 0)

    # --- loop + lifecycle ---

    def test_step_polls_and_ingests(self):
        self.radio.queued.append(self._frame(self._eid(1)))
        event = self.app.step()
        self.assertIsNotNone(event)
        self.assertEqual(self.app.metrics.get("received"), 1)
        self.assertIsNone(self.app.step())  # queue empty

    def test_run_is_bounded(self):
        self.radio.queued.append(self._frame(self._eid(1)))
        self.radio.queued.append(self._frame(self._eid(2)))
        steps = self.app.run(max_steps=5)
        self.assertEqual(steps, 5)
        self.assertEqual(self.app.metrics.get("received"), 2)

    def test_close_closes_radio_and_is_idempotent(self):
        self.app.close()
        self.assertTrue(self.radio.closed)
        self.assertEqual(len(self.app.events), 0)
        self.app.close()  # must not raise
        self.assertTrue(self.radio.closed)

    # --- post-review robustness ---

    def test_negative_max_future_is_rejected(self):
        with self.assertRaises(ValueError):
            self._make_app(max_future_seconds=-1)

    def test_poll_fault_does_not_kill_run_loop(self):
        radio = FaultyRadio([self._frame(self._eid(1))], faults=1)
        app = self._make_app(radio=radio)
        steps = app.run(max_steps=3)  # fault, frame, idle - the loop must survive
        self.assertEqual(steps, 3)
        self.assertEqual(app.metrics.get("poll_error"), 1)
        self.assertEqual(app.metrics.get("received"), 1)

    def test_report_with_invalid_fix_is_withheld(self):
        # Out-of-range latitude (|lat_e5| > 9000000): the app must withhold
        # (D03), not let ProtocolError escape to the caller.
        app = self._make_app(location=FixLocation(self.app_mod.Fix(99999999, 0, 9000, fresh=True)))
        self.assertIsNone(app.report())
        self.assertEqual(app.metrics.get("report_withheld_invalid_fix"), 1)
        self.assertEqual(len(app.radio.sent), 0)

    # --- guard boundaries + post-close contract ---

    def test_rate_limit_window_rolls_over(self):
        app = self._make_app(receive_limit=2, window_seconds=10)
        app.ingest(self._frame(self._eid(1)))
        app.ingest(self._frame(self._eid(2)))
        self.assertIsNone(app.ingest(self._frame(self._eid(3))))  # over the limit
        self.assertEqual(app.metrics.get("rate_limited"), 1)
        self.clock.now += 10  # window rolls over
        self.assertIsNotNone(app.ingest(self._frame(self._eid(4))))
        self.assertEqual(app.metrics.get("received"), 3)

    def test_alerts_returns_stored_oldest_first(self):
        self.app.ingest(self._frame(self._eid(1)))
        self.app.ingest(self._frame(self._eid(2)))
        alerts = self.app.alerts()
        self.assertEqual([event.event_id for event in alerts], [self._eid(1), self._eid(2)])

    def test_future_boundary_is_accepted(self):
        # The future guard is strict (>), so created_at == now + max_future passes.
        app = self._make_app(max_future_seconds=30)
        frame = self._frame(self._eid(1), created=self.clock.now + 30)
        self.assertIsNotNone(app.ingest(frame))

    def test_expiry_boundary_is_dropped(self):
        # expired() is now >= expires_at, so now == expires_at is already expired.
        frame = self._frame(self._eid(1), created=self.clock.now - 900, ttl=900)
        self.assertIsNone(self.app.ingest(frame))
        self.assertEqual(self.app.metrics.get("expired"), 1)

    def test_operations_are_inert_after_close(self):
        app = self._make_app(location=FixLocation(self.app_mod.Fix(5150000, 0, 9000, fresh=True)))
        app.close()
        self.assertIsNone(app.report())  # would send with a fresh fix; closed -> inert
        self.assertEqual(len(app.radio.sent), 0)
        self.assertIsNone(app.ingest(self._frame(self._eid(1))))  # must not refill
        self.assertEqual(len(app.events), 0)
        self.assertIsNone(app.step())


if __name__ == "__main__":
    unittest.main()
