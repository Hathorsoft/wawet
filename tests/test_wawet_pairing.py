"""Host-side tests for the Drive pairing/session core (``wawet_pairing.py``).

The pairing core is pure Python (injected registry + clock), so unlike the
bearer tests it needs no machine/lora stubs - just a real ``wawet_sec.KeyRegistry``
and a controllable clock. These tests exercise the ADR 0013/0014 policy: the
button-gated pairing window, the AUTHENTICATED pair exchange (window-nonce
freshness + proof-of-old-secret on re-pair), the authenticated single-active
session with handover, the last-active reconnect default, unpair tombstoning and
the credential entropy floor.

The rejection tests double as regression pins for the 20 December 2026
adversarial review: F-01 (re-pair identity hijack), F-02 (credential replay),
F-03 (unauthenticated connect), F-05 (declared-not-proven credentials) and
F-08 (unpair not durable).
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
    """A deterministic 16-byte key_id + 32-byte VARIED secret (never real).

    The secret bytes vary with ``i`` so they pass the pair() entropy floor, which
    rejects degenerate all-equal-byte secrets (adversarial review F-05).
    """
    key_id = bytes([0xA0 + n]) * 16
    secret = bytes(((n * 31 + i * 17) % 251) + 1 for i in range(32))
    return key_id, secret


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

    # --- helpers: the authenticated pair/connect flows ---

    def _pair_new(self, key_id, secret):
        """Pair a fresh key inside the current window (nonce-bound, no proof)."""
        return self.manager.pair(
            key_id,
            secret,
            self.manager.window_nonce(),
            None,
            owner_confirmed=True,
        )

    def _pair_repair(self, key_id, old_secret, new_secret):
        """Re-provision an existing key, proving the OLD secret (F-01 path)."""
        nonce = self.manager.window_nonce()
        proof = self.sec._tag(old_secret, self.pair_mod.PAIR_DOMAIN + nonce + key_id + new_secret)
        return self.manager.pair(key_id, new_secret, nonce, proof, owner_confirmed=True)

    def _connect(self, key_id, secret):
        """Claim the active session by answering a fresh challenge (F-03 path)."""
        challenge = self.manager.issue_connect_challenge()
        proof = self.sec._tag(secret, self.pair_mod.CONNECT_DOMAIN + challenge)
        return self.manager.connect(key_id, challenge, proof)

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

    # --- window nonce freshness (adversarial review F-02) ---

    def test_window_nonce_issued_on_open(self):
        self.manager.open_window()
        self.assertIsNotNone(self.manager.window_nonce())
        self.assertEqual(len(self.manager.window_nonce()), self.pair_mod.NONCE_SIZE)

    def test_window_nonce_changes_on_reopen(self):
        self.manager.open_window()
        first = self.manager.window_nonce()
        self.manager.open_window()  # button pressed again
        self.assertNotEqual(first, self.manager.window_nonce())

    def test_pair_rejects_missing_nonce(self):
        self.manager.open_window()
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.pair(self.kid1, self.sec1, None, None, owner_confirmed=True)

    def test_pair_rejects_stale_nonce_from_earlier_window(self):
        # Capture the nonce from window 1, then the owner reopens for window 2.
        self.manager.open_window()
        stale = self.manager.window_nonce()
        self.manager.close_window()
        self.manager.open_window()
        with self.assertRaises(self.pair_mod.PairingError):
            # A frame captured from window 1 must not pair in window 2.
            self.manager.pair(self.kid1, self.sec1, stale, None, owner_confirmed=True)

    # --- pairing: provisioning an owner key ---

    def test_pair_requires_open_window(self):
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.pair(self.kid1, self.sec1, None, None, owner_confirmed=True)

    def test_pair_pins_key_and_records_phone(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        self.assertTrue(self.registry.is_known(self.kid1))
        self.assertTrue(self.manager.is_paired(self.kid1))
        self.assertEqual(self.manager.trusted(), [self.kid1])

    def test_pair_after_window_is_rejected(self):
        self.manager.open_window()
        self.clock.now += 31
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.pair(
                self.kid1,
                self.sec1,
                self.manager.window_nonce(),
                None,
                owner_confirmed=True,
            )

    def test_pair_rejects_when_list_full(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        self._pair_new(self.kid2, self.sec2)
        self._pair_new(self.kid3, self.sec3)
        with self.assertRaises(self.pair_mod.PairingError):
            self._pair_new(self.kid4, self.sec4)

    # --- credential entropy floor (adversarial review F-05) ---

    def test_pair_rejects_degenerate_secret(self):
        self.manager.open_window()
        with self.assertRaises(self.pair_mod.PairingError):
            # All-zero secret: declared, not proven; rejected by the floor.
            self.manager.pair(
                self.kid1,
                bytes(32),
                self.manager.window_nonce(),
                None,
                owner_confirmed=True,
            )

    def test_pair_rejects_all_equal_byte_secret(self):
        self.manager.open_window()
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.pair(
                self.kid1,
                bytes([0xEE]) * 32,
                self.manager.window_nonce(),
                None,
                owner_confirmed=True,
            )

    def test_pair_rejects_repeated_block_secret(self):
        # R3-10: the entropy floor rejects a secret that is a short block
        # repeated to fill the credential (block_len > 1), which the old
        # all-equal-byte check missed - e.g. a 4-byte pattern repeated x8.
        self.manager.open_window()
        block = bytes([0x12, 0x34, 0x56, 0x78])
        with self.assertRaises(self.pair_mod.PairingError) as ctx:
            self.manager.pair(
                self.kid1,
                block * 8,  # 32 bytes: a 4-byte block repeated 8 times
                self.manager.window_nonce(),
                None,
                owner_confirmed=True,
            )
        self.assertIn("entropy", str(ctx.exception))

    def test_pair_accepts_varied_secret_no_false_positive(self):
        # Precision guard: only an exact full-credential repetition is refused,
        # so a CSPRNG-style varied secret (even one that happens to repeat a
        # byte) is still accepted - no false positives on real keys.
        self.manager.open_window()
        secret = bytes(((i * 37 + 11) % 251) + 1 for i in range(32))
        kid = self.manager.pair(
            self.kid1,
            secret,
            self.manager.window_nonce(),
            None,
            owner_confirmed=True,
        )
        self.assertTrue(self.manager.is_paired(kid))

    def test_pair_rejects_wrong_length_secret(self):
        self.manager.open_window()
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.pair(
                self.kid1,
                bytes(31),
                self.manager.window_nonce(),
                None,
                owner_confirmed=True,
            )

    def test_pair_rejects_wrong_length_key_id(self):
        self.manager.open_window()
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.pair(
                bytes(15),
                self.sec1,
                self.manager.window_nonce(),
                None,
                owner_confirmed=True,
            )

    # --- per-pairing owner confirmation (adversarial review R3-04) ---

    def test_pair_requires_owner_confirmation(self):
        # An open window is opportunity, not consent: without the owner's
        # explicit confirmation action the trusted list must not grow.
        self.manager.open_window()
        with self.assertRaises(self.pair_mod.PairingError) as ctx:
            self.manager.pair(self.kid1, self.sec1, self.manager.window_nonce(), None)
        self.assertIn("owner confirmation", str(ctx.exception))

    def test_pair_with_owner_confirmation_succeeds(self):
        self.manager.open_window()
        kid = self.manager.pair(
            self.kid1,
            self.sec1,
            self.manager.window_nonce(),
            None,
            owner_confirmed=True,
        )
        self.assertTrue(self.manager.is_paired(kid))
        self.assertEqual(self.manager.trusted(), [self.kid1])

    def test_owner_confirmation_does_not_bypass_other_checks(self):
        # Confirmation is necessary, not sufficient: a stale nonce still fails.
        self.manager.open_window()
        stale = self.manager.window_nonce()
        self.manager.open_window()
        with self.assertRaises(self.pair_mod.PairingError) as ctx:
            self.manager.pair(
                self.kid1,
                self.sec1,
                stale,
                None,
                owner_confirmed=True,
            )
        self.assertIn("nonce", str(ctx.exception))

    # --- re-pair requires proof of the old secret (adversarial review F-01) ---

    def test_repair_without_proof_rejected(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        attacker_secret = _key(9)[1]
        with self.assertRaises(self.pair_mod.PairingError):
            # Attacker knows the public key_id but not the victim's secret.
            self.manager.pair(
                self.kid1,
                attacker_secret,
                self.manager.window_nonce(),
                None,
                owner_confirmed=True,
            )
        # The victim's secret is untouched.
        self.assertEqual(self.registry.trust(self.kid1), self.sec1)

    def test_repair_with_wrong_proof_rejected(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        attacker_secret = _key(9)[1]
        wrong_proof = bytes(32)  # not an HMAC under the victim's secret
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.pair(
                self.kid1,
                attacker_secret,
                self.manager.window_nonce(),
                wrong_proof,
                owner_confirmed=True,
            )
        self.assertEqual(self.registry.trust(self.kid1), self.sec1)

    def test_repair_with_proof_refreshes_secret(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        new_secret = _key(9)[1]
        self._pair_repair(self.kid1, self.sec1, new_secret)
        # The legitimate owner (who holds the old secret) refreshed it.
        self.assertEqual(self.registry.trust(self.kid1), new_secret)
        self.assertEqual(len(self.manager.trusted()), 1)

    def test_repair_bypasses_list_full_cap_but_still_needs_proof(self):
        # Re-pair is allowed on a full list (it is not an addition), but only
        # with proof of the old secret - so the cap bypass cannot be abused.
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        self._pair_new(self.kid2, self.sec2)
        self._pair_new(self.kid3, self.sec3)
        new_secret = _key(9)[1]
        self._pair_repair(self.kid1, self.sec1, new_secret)  # allowed with proof
        self.assertEqual(self.registry.trust(self.kid1), new_secret)

    def test_repair_proof_bound_to_new_secret(self):
        # Round-2 review R2-02: the re-pair proof is bound to the key_id AND the
        # new secret, so a captured proof cannot be reused to substitute another.
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        nonce = self.manager.window_nonce()
        new_secret = _key(9)[1]
        # A valid proof the owner computed to refresh kid1 -> new_secret...
        proof = self.sec._tag(self.sec1, self.pair_mod.PAIR_DOMAIN + nonce + self.kid1 + new_secret)
        # ...is rejected when a MITM substitutes a different secret under it.
        attacker_secret = _key(10)[1]
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.pair(self.kid1, attacker_secret, nonce, proof, owner_confirmed=True)
        self.assertEqual(self.registry.trust(self.kid1), self.sec1)

    # --- session: single active, handover, last-active default ---

    def test_connect_requires_pairing(self):
        challenge = self.manager.issue_connect_challenge()
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.connect(self.kid1, challenge, bytes(32))

    def test_connect_makes_active(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        self._connect(self.kid1, self.sec1)
        self.assertEqual(self.manager.active(), self.kid1)
        self.assertEqual(self.manager.last_active(), self.kid1)

    def test_connect_paired_phone_after_window_closed(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        self.manager.close_window()
        self._connect(self.kid1, self.sec1)  # connecting needs no window, only pairing
        self.assertEqual(self.manager.active(), self.kid1)

    def test_handover_new_phone_takes_over(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        self._pair_new(self.kid2, self.sec2)
        self._connect(self.kid1, self.sec1)
        self._connect(self.kid2, self.sec2)  # the second phone takes over
        self.assertEqual(self.manager.active(), self.kid2)
        self.assertEqual(self.manager.last_active(), self.kid2)
        # the first phone stays paired (trusted) but is no longer active
        self.assertTrue(self.manager.is_paired(self.kid1))
        self.assertIn(self.kid1, self.manager.trusted())

    def test_disconnect_drops_active_but_keeps_paired(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        self._connect(self.kid1, self.sec1)
        self.manager.disconnect()
        self.assertIsNone(self.manager.active())
        self.assertTrue(self.manager.is_paired(self.kid1))
        self.assertEqual(self.manager.last_active(), self.kid1)  # reconnect default kept

    def test_stale_disconnect_cannot_drop_newer_session(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        self._pair_new(self.kid2, self.sec2)
        self._connect(self.kid1, self.sec1)
        self._connect(self.kid2, self.sec2)  # kid2 now active
        self.manager.disconnect(self.kid1)  # stale disconnect for kid1: no-op
        self.assertEqual(self.manager.active(), self.kid2)

    def test_trusted_preserves_pairing_order(self):
        self.manager.open_window()
        self._pair_new(self.kid2, self.sec2)
        self._pair_new(self.kid1, self.sec1)
        self.assertEqual(self.manager.trusted(), [self.kid2, self.kid1])

    # --- authenticated connect (adversarial review F-03) ---

    def test_connect_requires_challenge(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        with self.assertRaises(self.pair_mod.PairingError):
            # No challenge issued at all: key_id possession alone is not identity.
            self.manager.connect(self.kid1, None, None)

    def test_connect_rejects_missing_proof(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        challenge = self.manager.issue_connect_challenge()
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.connect(self.kid1, challenge, None)

    def test_connect_rejects_wrong_secret_proof(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        self._pair_new(self.kid2, self.sec2)
        challenge = self.manager.issue_connect_challenge()
        # kid1 tries to claim the session proving with kid2's secret.
        wrong_proof = self.sec._tag(self.sec2, self.pair_mod.CONNECT_DOMAIN + challenge)
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.connect(self.kid1, challenge, wrong_proof)
        self.assertIsNone(self.manager.active())

    def test_connect_rejects_replayed_challenge(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        challenge = self.manager.issue_connect_challenge()
        proof = self.sec._tag(self.sec1, self.pair_mod.CONNECT_DOMAIN + challenge)
        self.manager.connect(self.kid1, challenge, proof)  # first use succeeds
        self.manager.disconnect()
        # A captured (challenge, proof) pair must not replay: the challenge is spent.
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.connect(self.kid1, challenge, proof)

    def test_connect_rejects_stale_challenge(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        stale = self.manager.issue_connect_challenge()
        self.manager.issue_connect_challenge()  # Drive issues a newer challenge
        proof = self.sec._tag(self.sec1, self.pair_mod.CONNECT_DOMAIN + stale)
        with self.assertRaises(self.pair_mod.PairingError):
            self.manager.connect(self.kid1, stale, proof)

    # --- unpair / retire / tombstone ---

    def test_unpair_removes_and_retires(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        self.manager.unpair(self.kid1)
        self.assertFalse(self.manager.is_paired(self.kid1))
        self.assertFalse(self.registry.is_known(self.kid1))
        self.assertEqual(self.manager.trusted(), [])

    def test_unpair_tombstones_id_against_repair(self):
        # Adversarial review F-08: a removed phone must not re-admit itself.
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        self.manager.unpair(self.kid1)
        self.manager.open_window()  # owner presses the button again
        thief_secret = _key(9)[1]
        with self.assertRaises(self.pair_mod.PairingError):
            # Even with a valid nonce, the tombstoned id is refused.
            self.manager.pair(
                self.kid1,
                thief_secret,
                self.manager.window_nonce(),
                None,
                owner_confirmed=True,
            )
        self.assertFalse(self.manager.is_paired(self.kid1))

    def test_unpair_active_clears_active_and_last_active(self):
        self.manager.open_window()
        self._pair_new(self.kid1, self.sec1)
        self._connect(self.kid1, self.sec1)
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


class ConfirmationNumberTest(unittest.TestCase):
    """Numeric-comparison confirmation derivation (ADR 0014, maintainer input)."""

    @classmethod
    def setUpClass(cls):
        cls.pair_mod, cls.sec = _load()

    def setUp(self):
        self.secret = bytes(((i * 31 + 7) % 251) + 1 for i in range(32))
        self.nonce = bytes(range(8))

    def _domain_number(self, domain, mod):
        digest = self.sec._tag(self.secret, domain + self.nonce)
        return int.from_bytes(digest[:4], "big") % mod

    def test_deterministic(self):
        a = self.pair_mod.confirmation_number(self.secret, self.nonce)
        b = self.pair_mod.confirmation_number(self.secret, self.nonce)
        self.assertEqual(a, b)

    def test_in_range(self):
        n = self.pair_mod.confirmation_number(self.secret, self.nonce)
        self.assertIsInstance(n, int)
        self.assertGreaterEqual(n, 0)
        self.assertLess(n, 10**self.pair_mod.CONFIRM_DIGITS)

    def test_zero_padded_display_width(self):
        n = self.pair_mod.confirmation_number(self.secret, self.nonce)
        width = self.pair_mod.CONFIRM_DIGITS
        self.assertEqual(len(f"{n:0{width}d}"), width)

    def test_changes_with_nonce(self):
        a = self.pair_mod.confirmation_number(self.secret, self.nonce)
        b = self.pair_mod.confirmation_number(self.secret, bytes(range(1, 9)))
        self.assertNotEqual(a, b)

    def test_changes_with_secret(self):
        other = bytes(((i * 17 + 3) % 251) + 1 for i in range(32))
        a = self.pair_mod.confirmation_number(self.secret, self.nonce)
        b = self.pair_mod.confirmation_number(other, self.nonce)
        self.assertNotEqual(a, b)

    def test_domain_separated_from_pair_and_connect_proofs(self):
        mod = 10**self.pair_mod.CONFIRM_DIGITS
        n = self.pair_mod.confirmation_number(self.secret, self.nonce)
        pair_like = self._domain_number(self.pair_mod.PAIR_DOMAIN, mod)
        connect_like = self._domain_number(self.pair_mod.CONNECT_DOMAIN, mod)
        self.assertNotEqual(n, pair_like)
        self.assertNotEqual(n, connect_like)

    def test_rejects_wrong_sized_secret(self):
        with self.assertRaises(self.pair_mod.PairingError):
            self.pair_mod.confirmation_number(b"short", self.nonce)

    def test_rejects_wrong_sized_nonce(self):
        with self.assertRaises(self.pair_mod.PairingError):
            self.pair_mod.confirmation_number(self.secret, b"short")


if __name__ == "__main__":
    unittest.main()
