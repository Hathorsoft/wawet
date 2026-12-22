"""Host-side tests for pairing-state persistence (``wawet_store.py`` plus the
``wawet_pairing`` / ``wawet_sec`` persistence seams).

These prove the car-stereo promise in pure Python (no board): pair once, stay
paired across a reboot. They cover the serialisation round-trip, the fail-safe on
a corrupt or foreign blob, and the end-to-end restore of trusted phones, pinned
secrets, tombstones and the last-active default - while the ephemeral session
slots (active session, open window, connect challenge) stay closed after restore.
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
    """Import the firmware persistence + pairing modules (pure Python)."""
    added = _FIRMWARE not in sys.path
    if added:
        sys.path.insert(0, _FIRMWARE)
    try:
        import wawet_pairing
        import wawet_sec
        import wawet_store
    finally:
        if added:
            sys.path.remove(_FIRMWARE)
    return wawet_pairing, wawet_sec, wawet_store


class Clock:
    """A monotonic, controllable clock (matches the injected-clock design)."""

    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        self.t += 1.0
        return self.t


def _credential(seed):
    """Deterministic, non-repeating ``(key_id, secret)``.

    Built inside a function (never module-level key-like bytes) and spaced so no
    exact repetition exists, clearing the pairing entropy floor.
    """
    key_id = bytes([(seed + i) % 256 for i in range(16)])
    secret = bytes([(seed * 7 + i * 3) % 256 for i in range(32)])
    return key_id, secret


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.pairing, self.sec, self.store = _load()

    def test_round_trip(self):
        key_id, secret = _credential(1)
        state = {
            "secrets": [(key_id, secret)],
            "retired": [],
            "devices": [(key_id, 12)],
            "last_active": key_id,
            "tombstones": [],
        }
        blob = self.store.encode_state(state)
        self.assertEqual(self.store.decode_state(blob), state)

    def test_empty_state_round_trip(self):
        state = {
            "secrets": [],
            "retired": [],
            "devices": [],
            "last_active": None,
            "tombstones": [],
        }
        blob = self.store.encode_state(state)
        self.assertEqual(self.store.decode_state(blob), state)

    def test_decode_rejects_foreign_blob(self):
        with self.assertRaises(ValueError):
            self.store.decode_state(b"not a wawet blob at all\n")

    def test_decode_rejects_unknown_tag(self):
        with self.assertRaises(ValueError):
            self.store.decode_state(b"WAWET-PAIR-1\nX deadbeef\n")

    def test_decode_rejects_odd_hex(self):
        with self.assertRaises(ValueError):
            self.store.decode_state(b"WAWET-PAIR-1\nT abc\n")

    def test_memory_store_read_write(self):
        store = self.store.MemoryStore()
        self.assertIsNone(store.read())
        store.write(b"abc")
        self.assertEqual(store.read(), b"abc")


class RegistryPersistenceTest(unittest.TestCase):
    def setUp(self):
        self.pairing, self.sec, self.store = _load()

    def test_export_import_round_trip(self):
        key_id, secret = _credential(2)
        registry = self.sec.KeyRegistry()
        registry.pin(key_id, secret)
        secrets, retired = registry.export()
        restored = self.sec.KeyRegistry()
        restored.import_(secrets, retired)
        self.assertEqual(restored.trust(key_id), secret)

    def test_import_rejects_wrong_secret_length(self):
        registry = self.sec.KeyRegistry()
        key_id, _ = _credential(3)
        with self.assertRaises(self.sec.IntegrityError):
            registry.import_([(key_id, b"\x00" * 31)], [])


class PairingPersistenceTest(unittest.TestCase):
    def setUp(self):
        self.pairing, self.sec, self.store = _load()
        self.clock = Clock()

    def _manager(self, store=None):
        registry = self.sec.KeyRegistry()
        return self.pairing.PairingManager(registry, self.clock, window_seconds=30, store=store)

    def _pair(self, manager, seed):
        key_id, secret = _credential(seed)
        manager.open_window()
        manager.pair(key_id, secret, manager.window_nonce(), None, owner_confirmed=True)
        return key_id, secret

    def _connect(self, manager, key_id, secret):
        challenge = manager.issue_connect_challenge()
        proof = self.sec._tag(secret, self.pairing.CONNECT_DOMAIN + challenge)
        manager.connect(key_id, challenge, proof)

    def test_pair_survives_reboot(self):
        store = self.store.MemoryStore()
        manager = self._manager(store=store)
        key_id, secret = self._pair(manager, 1)
        revived = self._manager(store=store)  # simulate a reboot over the same store
        self.assertTrue(revived.is_paired(key_id))
        self.assertEqual(revived.trusted(), [key_id])
        self.assertEqual(revived.registry.trust(key_id), secret)

    def test_unpair_and_tombstone_survive_reboot(self):
        store = self.store.MemoryStore()
        manager = self._manager(store=store)
        key_id, _ = self._pair(manager, 1)
        manager.unpair(key_id)
        revived = self._manager(store=store)
        self.assertFalse(revived.is_paired(key_id))
        # The tombstone is durable: the id cannot be re-paired in a later window.
        revived.open_window()
        nonce = revived.window_nonce()
        re_secret = _credential(9)[1]
        with self.assertRaises(self.pairing.PairingError):
            revived.pair(key_id, re_secret, nonce, None, owner_confirmed=True)

    def test_last_active_survives_reboot(self):
        store = self.store.MemoryStore()
        manager = self._manager(store=store)
        key_id, secret = self._pair(manager, 1)
        self._connect(manager, key_id, secret)
        revived = self._manager(store=store)
        self.assertEqual(revived.last_active(), key_id)

    def test_active_session_is_not_persisted(self):
        store = self.store.MemoryStore()
        manager = self._manager(store=store)
        key_id, secret = self._pair(manager, 1)
        self._connect(manager, key_id, secret)
        revived = self._manager(store=store)
        # The session is ephemeral: nothing is active until a phone re-authenticates.
        self.assertIsNone(revived.active())
        self.assertEqual(revived.last_active(), key_id)

    def test_corrupt_blob_fails_safe(self):
        store = self.store.MemoryStore()
        store.write(b"WAWET-PAIR-1\nS zzzz not-hex\n")
        # A foreign/corrupt blob must not brick the Drive: it starts fresh.
        manager = self._manager(store=store)
        self.assertEqual(manager.trusted(), [])
        self.assertFalse(manager.is_paired(b"\x00" * 16))

    def test_no_store_is_ram_only(self):
        manager = self._manager(store=None)
        key_id, _ = self._pair(manager, 1)
        self.assertTrue(manager.is_paired(key_id))
        # Nothing was persisted anywhere: unchanged RAM-only behaviour.
        self.assertIsNone(manager._store)

    def test_multiple_phones_survive_reboot(self):
        store = self.store.MemoryStore()
        manager = self._manager(store=store)
        first = self._pair(manager, 1)[0]
        second = self._pair(manager, 2)[0]
        revived = self._manager(store=store)
        self.assertEqual(sorted(revived.trusted()), sorted([first, second]))


if __name__ == "__main__":
    unittest.main()
