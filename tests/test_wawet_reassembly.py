"""Host-side tests for the Drive pair-reassembly core (``wawet_reassembly.py``).

These pin the ``ble-gatt.md`` reassembly contract that round-3 finding R3-01
showed the inline peripheral reassembly was violating: the total-length cap
(before any allocation), the oversized-fragment bounds check (no buffer growth
past the allocation), contiguous offsets, version/length/replay rejection, the
five-second timeout, and the disconnect/error clear. Pure logic with an injected
clock, so no BLE stubs are needed.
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
    """Import the firmware reassembly module (pure Python; no stubs)."""
    added = _FIRMWARE not in sys.path
    if added:
        sys.path.insert(0, _FIRMWARE)
    try:
        import wawet_reassembly
    finally:
        if added:
            sys.path.remove(_FIRMWARE)
    return wawet_reassembly


class Clock:
    """Controllable monotonic millisecond clock."""

    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now

    def advance(self, ms):
        self.now += ms


def _body(size=56, seed=1):
    """Deterministic non-repeating body bytes (never all-equal)."""
    return bytes(((seed * 31 + i * 17 + 11) % 251) + 1 for i in range(size))


class PairReassemblerTest(unittest.TestCase):
    def setUp(self):
        self.mod = _load()
        self.clock = Clock()
        self.rs = self.mod.PairReassembler(self.clock)

    def _feed(self, chunk, total=56, offset=0, req_id=1, version=1):
        return self.rs.feed(version, req_id, total, offset, chunk)

    def test_single_fragment_completes(self):
        body = _body()
        self.assertEqual(self._feed(body), body)

    def test_fragmented_body_reassembles_in_order(self):
        body = _body()
        for off in (0, 10, 20, 30, 40):
            self.assertIsNone(self._feed(body[off : off + 10], offset=off))
        self.assertEqual(self._feed(body[50:56], offset=50), body)

    def test_total_cap_rejects_oversized_total(self):
        # R3-01: the attacker-controlled u16 total is capped BEFORE allocating.
        with self.assertRaises(self.mod.ReassemblyError) as ctx:
            self._feed(_body(10), total=65535)
        self.assertIn("total too large", str(ctx.exception))

    def test_total_cap_boundary(self):
        with self.assertRaises(self.mod.ReassemblyError):
            self._feed(_body(10), total=513)
        rs = self.mod.PairReassembler(Clock())
        body = _body(512)
        self.assertEqual(rs.feed(1, 1, 512, 0, body), body)

    def test_oversized_fragment_rejected_no_growth(self):
        # R3-01: a chunk overrunning the declared total is rejected, not used to
        # grow the buffer past its allocation; the reassembler stays usable.
        with self.assertRaises(self.mod.ReassemblyError) as ctx:
            self._feed(_body(240), total=56, offset=0)
        self.assertIn("overruns", str(ctx.exception))
        body = _body()
        self.assertEqual(self._feed(body), body)

    def test_fragment_overrun_mid_request(self):
        body = _body()
        self.assertIsNone(self._feed(body[0:10], offset=0))
        with self.assertRaises(self.mod.ReassemblyError):
            self._feed(_body(50, seed=9), total=56, offset=10)  # 10 + 50 > 56

    def test_offset_gap_rejected(self):
        with self.assertRaises(self.mod.ReassemblyError) as ctx:
            self._feed(_body(10), offset=10)  # first fragment must start at 0
        self.assertIn("gap", str(ctx.exception))

    def test_wrong_version_rejected(self):
        with self.assertRaises(self.mod.ReassemblyError) as ctx:
            self._feed(_body(), version=2)
        self.assertIn("version", str(ctx.exception))

    def test_changing_length_rejected(self):
        body = _body()
        self.assertIsNone(self._feed(body[0:10], offset=0, total=56))
        with self.assertRaises(self.mod.ReassemblyError) as ctx:
            self._feed(body[10:20], offset=10, total=64)
        self.assertIn("changing length", str(ctx.exception))

    def test_timeout_rejected(self):
        rs = self.mod.PairReassembler(self.clock)
        body = _body()
        self.assertIsNone(rs.feed(1, 1, 56, 0, body[0:10]))
        self.clock.advance(5001)  # exceed the five-second window
        with self.assertRaises(self.mod.ReassemblyError) as ctx:
            rs.feed(1, 1, 56, 10, body[10:20])
        self.assertIn("timeout", str(ctx.exception))

    def test_replay_rejected(self):
        body = _body()
        self.assertEqual(self._feed(body, req_id=1), body)
        with self.assertRaises(self.mod.ReassemblyError) as ctx:
            self._feed(body, req_id=1)
        self.assertIn("replayed", str(ctx.exception))

    def test_multiple_requests_sequential(self):
        body_a = _body(seed=1)
        body_b = _body(seed=2)
        self.assertEqual(self._feed(body_a, req_id=1), body_a)
        self.assertEqual(self._feed(body_b, req_id=2), body_b)

    def test_empty_fragment_rejected(self):
        with self.assertRaises(self.mod.ReassemblyError) as ctx:
            self._feed(b"")
        self.assertIn("empty fragment", str(ctx.exception))

    def test_empty_total_rejected(self):
        with self.assertRaises(self.mod.ReassemblyError) as ctx:
            self._feed(_body(10), total=0)
        self.assertIn("empty total", str(ctx.exception))

    def test_reset_clears_pending_state(self):
        body = _body()
        self.assertIsNone(self._feed(body[0:10], offset=0))
        self.rs.reset()  # e.g. on disconnect
        # After a reset the next fragment at offset 0 starts fresh (no stale gap).
        self.assertEqual(self._feed(body, offset=0), body)

    def test_progress_reports_inflight(self):
        body = _body()
        self.assertEqual(self.rs.progress(), (0, 0))
        self.assertIsNone(self._feed(body[0:10], offset=0))
        self.assertEqual(self.rs.progress(), (10, 56))


if __name__ == "__main__":
    unittest.main()
