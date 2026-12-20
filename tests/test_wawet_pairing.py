"""Host-side tests for the Drive pairing/session core (``wawet_pairing.py``).

The pairing core is pure Python (injected registry + clock), so unlike the
bearer tests it needs no machine/lora stubs - just a real ``wawet_sec.KeyRegistry``
and a controllable clock. These tests exercise the ADR 0013 policy: the
button-gated pairing window, owner-key provisioning into the registry, the
single-active session with handover, the last-active reconnect default and
unpair/retire.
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
    """Import the firmware pairing + security modules (pure Python; no stubs)."""
    added = _FIRMWARE not in sys.path
    if added:
        sys.path.insert(0, _FIRMWARE)
    try:
        import wawet_pairing
        import wawet_sec
    finally:
        if added:
            sys.path.remove(_FIRMWARE)
    return wawet_pairing, wawet_sec


class Clock:
    """Controllable Unix-time callable (seconds)."""

    def __init__(self, start=100000):
        self.now = start

    def __call__(self):
        return self.now


def _key(n):
    """A deterministic 16-byte key_id + 32-byte secret (function-local, never real)."""
    return bytes([0xA0 + n]) * 16, bytes([0xB0 + n]) * 32


class PairingManagerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pair_mod, cls.sec = _load()

    def setUp(self):
        self.clock = Clock()
        self.registry = self.sec.KeyRegistry()
        self.manager = self.pair_mod.PairingManager(
            registry=self.registry, clock=self.clock, window_seconds=30, max_devices=3
        )
        self.kid1, self.sec1 = _key(1)
        self.kid2, self.sec2 = _key(2)
        self.kid3, self.sec3 = _key(3)
        self.kid4, self.sec4 = _key(4)

    # --- pairing window (the deliberate button press) ---

    def test_window_closed_initially(self):
        self.assertFalse(self.manager.pairing_open())

    def test_window_opens_on_button(self):
        self.manager.open_window()
        self.assertTrue(self.manager.pairing_open())

    def test_window_stays_open_before_expiry(self):
        self.manager.open_window()
        self.clock.now += 29
        self.assertTrue(self.manager.pairing_open())

    def test_window_expires_after_window_seconds(self):
        self.manager.open_window()
        self.clock.now += 30
        self.assertFalse(self.manager.pairing_open())

    def test_close_window_early(self):
        self.manager.open_window()
        self.manager.close_window()
        self.assertFalse(self.manager.pairing_open())

    def test_open_window_restarts_timer(self):
        self.manager.open_window()
        self.clock.now += 20
        self.manager.open_window()  # button again: the window restarts
        self.clock.now += 20
        self.assertTrue(self.manager.pairing_open())  # 20s into a fresh 30s window

    # --- pairing: provisioning an owner key ---

    def test_pair_requires_open_window(self):
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.pair(self.kid1, self.sec1)

    def test_pair_pins_key_and_records_phone(self):
        self.manager.open_window()
        self.manager.pair(self.kid1, self.sec1)
        self.assertTrue(self.registry.is_known(self.kid1))
        self.assertTrue(self.manager.is_paired(self.kid1))
        self.assertEqual(self.manager.trusted(), [self.kid1])

    def test_pair_after_window_is_rejected(self):
        self.manager.open_window()
        self.clock.now += 31
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.pair(self.kid1, self.sec1)

    def test_pair_rejects_when_list_full(self):
        self.manager.open_window()
        self.manager.pair(self.kid1, self.sec1)
        self.manager.pair(self.kid2, self.sec2)
        self.manager.pair(self.kid3, self.sec3)
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.pair(self.kid4, self.sec4)

    def test_repair_existing_key_refreshes_secret(self):
        self.manager.open_window()
        self.manager.pair(self.kid1, self.sec1)
        self.manager.pair(self.kid1, bytes([0xEE]) * 32)  # re-provision the same phone
        self.assertTrue(self.registry.is_known(self.kid1))
        self.assertEqual(len(self.manager.trusted()), 1)

    # --- session: single active, handover, last-active default ---

    def test_connect_requires_pairing(self):
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.connect(self.kid1)

    def test_connect_makes_active(self):
        self.manager.open_window()
        self.manager.pair(self.kid1, self.sec1)
        self.manager.connect(self.kid1)
        self.assertEqual(self.manager.active(), self.kid1)
        self.assertEqual(self.manager.last_active(), self.kid1)

    def test_connect_paired_phone_after_window_closed(self):
        self.manager.open_window()
        self.manager.pair(self.kid1, self.sec1)
        self.manager.close_window()
        self.manager.connect(self.kid1)  # connecting needs no window, only pairing
        self.assertEqual(self.manager.active(), self.kid1)

    def test_handover_new_phone_takes_over(self):
        self.manager.open_window()
        self.manager.pair(self.kid1, self.sec1)
        self.manager.pair(self.kid2, self.sec2)
        self.manager.connect(self.kid1)
        self.manager.connect(self.kid2)  # the second phone takes over
        self.assertEqual(self.manager.active(), self.kid2)
        self.assertEqual(self.manager.last_active(), self.kid2)
        # the first phone stays paired (trusted) but is no longer active
        self.assertTrue(self.manager.is_paired(self.kid1))
        self.assertIn(self.kid1, self.manager.trusted())

    def test_disconnect_drops_active_but_keeps_paired(self):
        self.manager.open_window()
        self.manager.pair(self.kid1, self.sec1)
        self.manager.connect(self.kid1)
        self.manager.disconnect()
        self.assertIsNone(self.manager.active())
        self.assertTrue(self.manager.is_paired(self.kid1))
        self.assertEqual(self.manager.last_active(), self.kid1)  # reconnect default kept

    def test_stale_disconnect_cannot_drop_newer_session(self):
        self.manager.open_window()
        self.manager.pair(self.kid1, self.sec1)
        self.manager.pair(self.kid2, self.sec2)
        self.manager.connect(self.kid1)
        self.manager.connect(self.kid2)  # kid2 now active
        self.manager.disconnect(self.kid1)  # stale disconnect for kid1: no-op
        self.assertEqual(self.manager.active(), self.kid2)

    def test_trusted_preserves_pairing_order(self):
        self.manager.open_window()
        self.manager.pair(self.kid2, self.sec2)
        self.manager.pair(self.kid1, self.sec1)
        self.assertEqual(self.manager.trusted(), [self.kid2, self.kid1])

    # --- unpair / retire ---

    def test_unpair_removes_and_retires(self):
        self.manager.open_window()
        self.manager.pair(self.kid1, self.sec1)
        self.manager.unpair(self.kid1)
        self.assertFalse(self.manager.is_paired(self.kid1))
        self.assertFalse(self.registry.is_known(self.kid1))
        self.assertEqual(self.manager.trusted(), [])

    def test_unpair_active_clears_active_and_last_active(self):
        self.manager.open_window()
        self.manager.pair(self.kid1, self.sec1)
        self.manager.connect(self.kid1)
        self.manager.unpair(self.kid1)
        self.assertIsNone(self.manager.active())
        self.assertIsNone(self.manager.last_active())

    def test_unpair_unknown_raises(self):
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.unpair(self.kid1)

    # --- construction guards ---

    def test_negative_window_rejected(self):
        with self.assertRaises(ValueError):
            self.pair_mod.PairingManager(
                registry=self.registry, clock=self.clock, window_seconds=-1
            )

    def test_zero_max_devices_rejected(self):
        with self.assertRaises(ValueError):
            self.pair_mod.PairingManager(registry=self.registry, clock=self.clock, max_devices=0)

    def test_zero_window_means_no_window(self):
        manager = self.pair_mod.PairingManager(
            registry=self.registry, clock=self.clock, window_seconds=0
        )
        manager.open_window()
        self.assertFalse(manager.pairing_open())  # a 0s window is closed immediately


if __name__ == "__main__":
    unittest.main()
