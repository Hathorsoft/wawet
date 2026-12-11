import os
import unittest

from wawet.protocol import ProtocolError, RoadEvent
from wawet.security import (
    V2_SIZE,
    CorroborationTracker,
    FloodGuard,
    Ingest,
    IntegrityError,
    KeyPair,
    KeyRegistry,
    ReplayGuard,
    decode_signed,
    encode_signed,
    sign_event,
    signature_valid,
    verify_signed,
)


def event(category: int = 1) -> RoadEvent:
    return RoadEvent(
        event_id=os.urandom(16),
        category=category,
        latitude_e5=5220000,
        longitude_e5=90000,
        heading_cdeg=None,
        created_at=1801652400,
        ttl_seconds=300,
        radius_m=80,
    )


def like(event: RoadEvent, **changes: object) -> RoadEvent:
    fields = {
        "event_id": event.event_id,
        "category": event.category,
        "latitude_e5": event.latitude_e5,
        "longitude_e5": event.longitude_e5,
        "heading_cdeg": event.heading_cdeg,
        "created_at": event.created_at,
        "ttl_seconds": event.ttl_seconds,
        "radius_m": event.radius_m,
    }
    fields.update(changes)
    return RoadEvent(**fields)  # type: ignore[arg-type]


def key(seed: int) -> KeyPair:
    return KeyPair.from_pinned(key_id=bytes([seed] + [0] * 15), secret=bytes([seed] * 32))


class EnvelopeTests(unittest.TestCase):
    def test_round_trip_and_size(self) -> None:
        signed = sign_event(event(), key(1))
        wire = encode_signed(signed)
        self.assertEqual(len(wire), V2_SIZE)  # exactly 86 bytes, smaller than
        # the repo's grounded research-format maxima (293 binary / 309 CBOR).
        back = decode_signed(wire)
        self.assertEqual(back.event, signed.event)
        self.assertEqual(back.key_id, signed.key_id)
        self.assertEqual(back.signature, signed.signature)

    def test_domain_separation_across_keys(self) -> None:
        ev = event()
        # A valid tag for key A must not verify as key B.
        signed_a = sign_event(ev, key(1))
        forged = type(signed_a)(ev, key(2).key_id, signed_a.signature)
        registry = KeyRegistry()
        registry.pin(key(1).key_id, key(1).secret)
        registry.pin(key(2).key_id, key(2).secret)
        with self.assertRaises(IntegrityError):
            verify_signed(forged, registry)

    def test_signature_binds_event_fields(self) -> None:
        signed = sign_event(event(), key(3))
        registry = KeyRegistry()
        registry.pin(key(3).key_id, key(3).secret)
        self.assertTrue(verify_signed(signed, registry))
        # Mutate fields: same key, different event -> tag no longer matches.
        other = like(signed.event, category=2, latitude_e5=5220001)
        with self.assertRaises(IntegrityError):
            verify_signed(type(signed)(other, signed.key_id, signed.signature), registry)

    def test_wire_fuzz(self) -> None:
        for _ in range(256):
            payload = os.urandom(V2_SIZE)
            try:
                signed = decode_signed(payload)
            except (ProtocolError, IntegrityError):
                continue
            self.assertEqual(encode_signed(signed), payload)

    def test_signature_valid_is_bool(self) -> None:
        registry = KeyRegistry()
        registry.pin(key(1).key_id, key(1).secret)
        good = sign_event(event(), key(1))
        self.assertTrue(signature_valid(good, registry))
        self.assertFalse(signature_valid(sign_event(event(), key(2)), registry))  # unpinned

    def test_keypair_new_is_random(self) -> None:
        a = KeyPair.new()
        b = KeyPair.new()
        self.assertEqual(len(a.key_id), 16)
        self.assertEqual(len(a.secret), 32)
        self.assertNotEqual(a.key_id, b.key_id)
        self.assertNotEqual(a.secret, b.secret)


class KeyLifecycleTests(unittest.TestCase):
    def test_pin_rotate_retire(self) -> None:
        registry = KeyRegistry()
        registry.pin(key(1).key_id, key(1).secret)
        signed = sign_event(event(), key(1))
        self.assertTrue(verify_signed(signed, registry))
        # Rotate the secret under the same key id.
        new_secret = bytes([9] * 32)
        registry.rotate(key(1).key_id, new_secret)
        with self.assertRaises(IntegrityError):
            verify_signed(signed, registry)  # old tag now fails
        rotated = sign_event(event(), KeyPair(key(1).key_id, new_secret))
        self.assertTrue(verify_signed(rotated, registry))
        # Retire: the key is revoked.
        registry.retire(key(1).key_id)
        self.assertFalse(registry.is_known(key(1).key_id))
        with self.assertRaises(IntegrityError):
            verify_signed(rotated, registry)

    def test_full_registry_refuses_new_pins(self) -> None:
        registry = KeyRegistry(max_keys=2)
        registry.pin(key(1).key_id, key(1).secret)
        registry.pin(key(2).key_id, key(2).secret)
        with self.assertRaises(IntegrityError):
            registry.pin(key(3).key_id, key(3).secret)


class ReplayTests(unittest.TestCase):
    def test_new_duplicate_conflict(self) -> None:
        guard = ReplayGuard()
        ev = event()
        self.assertEqual(guard.accept(ev), "new")
        self.assertEqual(guard.accept(ev), "duplicate")  # exact replay (same canonical body)
        self.assertEqual(guard.accept(like(ev, category=2)), "conflict")  # same id, other body

    def test_bounded_eviction(self) -> None:
        guard = ReplayGuard(max_entries=8)
        for _ in range(20):
            guard.accept(event())  # each has a distinct random event id
        self.assertLessEqual(len(guard), 8)

    def test_prune_by_expiry(self) -> None:
        guard = ReplayGuard()
        ev = event()
        guard.accept(ev)
        self.assertEqual(len(guard), 1)
        self.assertEqual(guard.prune(now=ev.expires_at), 1)
        self.assertEqual(len(guard), 0)


class FloodTests(unittest.TestCase):
    def test_denies_over_window(self) -> None:
        guard = FloodGuard(window_s=60, limit=3)
        self.assertTrue(guard.admit(key(1).key_id, now=0))
        self.assertTrue(guard.admit(key(1).key_id, now=1))
        self.assertTrue(guard.admit(key(1).key_id, now=2))
        self.assertFalse(guard.admit(key(1).key_id, now=3))  # over the limit
        self.assertTrue(guard.admit(key(1).key_id, now=70))  # window slid

    def test_per_key_isolation(self) -> None:
        guard = FloodGuard(window_s=60, limit=2)
        self.assertTrue(guard.admit(key(1).key_id, now=0))
        self.assertTrue(guard.admit(key(1).key_id, now=1))
        self.assertFalse(guard.admit(key(1).key_id, now=2))  # key 1 over the limit
        self.assertTrue(guard.admit(key(2).key_id, now=2))  # other key unaffected

    def test_bounded_keys(self) -> None:
        guard = FloodGuard(window_s=60, limit=1, max_keys=4)
        for i in range(10):
            guard.admit(key(i).key_id, now=0)
        self.assertLessEqual(len(guard), 4)


class SybilCorroborationTests(unittest.TestCase):
    def test_unpinned_keys_are_rejected(self) -> None:
        # Primary Sybil gate: self-minted (unpinned) keys sign nothing valid.
        registry = KeyRegistry()
        ev = event()
        rejected = 0
        for i in range(100):
            with self.assertRaises(IntegrityError):
                verify_signed(sign_event(ev, key(i)), registry)
            rejected += 1
        self.assertEqual(rejected, 100)

    def test_corroboration_is_bounded(self) -> None:
        tracker = CorroborationTracker(max_score=4.0)
        ev_id = event().event_id
        for i in range(100):  # a burst of fresh keys
            tracker.observe(key(i).key_id, ev_id, now=0)
        self.assertLessEqual(tracker.score(ev_id, now=0), 4.0)

    def test_mature_key_weights_more_than_fresh(self) -> None:
        tracker = CorroborationTracker()
        tracker.observe(key(1).key_id, b"E", now=0)
        fresh_score = tracker.score(b"E", now=0)  # age 0 -> fresh_weight
        mature_score = tracker.score(b"E", now=600)  # past the fresh window -> weight_cap
        self.assertLess(fresh_score, mature_score)

    def test_independent_keys_add_corroboration(self) -> None:
        # Inversion check (was the core bug): corroboration must come from
        # independent keys on the same event, not one key's past report volume.
        solo = CorroborationTracker()
        solo.observe(key(1).key_id, b"E", now=0)
        solo_score = solo.score(b"E", now=10000)  # one fully-mature key, capped at weight_cap
        self.assertAlmostEqual(solo_score, 1.0)
        fleet = CorroborationTracker()
        for i in range(4):
            fleet.observe(key(i).key_id, b"E", now=0)  # four fresh independent keys
        self.assertGreater(fleet.score(b"E", now=0), solo_score)  # 4 * 0.3 = 1.2 > 1.0

    def test_replay_does_not_add_corroboration(self) -> None:
        tracker = CorroborationTracker()
        tracker.observe(key(1).key_id, b"E", now=0)
        once = tracker.score(b"E", now=0)
        for _ in range(50):  # repeated observations of the same event
            tracker.observe(key(1).key_id, b"E", now=0)
        self.assertEqual(tracker.score(b"E", now=0), once)

    def test_observe_is_a_true_noop_when_key_table_full(self) -> None:
        # The observe() bug: a distinct-event flood must NOT evict real
        # corroborations once the key table is full (bounded, no empty entries).
        tracker = CorroborationTracker(max_keys=2, max_distinct=2)
        tracker.observe(key(1).key_id, b"real", now=0)
        tracker.observe(key(2).key_id, b"real", now=0)
        real_before = tracker.score(b"real", now=0)
        real_len_before = len(tracker)
        # A flood of brand-new keys + brand-new events, all rejected (table full).
        for i in range(20):
            tracker.observe(bytes([200 + i] + [0] * 15), b"junk%d" % i, now=0)
        self.assertEqual(len(tracker), real_len_before)  # no event-slot pollution
        self.assertGreaterEqual(tracker.score(b"real", now=0), real_before)  # intact


class IngestTests(unittest.TestCase):
    def _registry(self, *seeds: int) -> KeyRegistry:
        registry = KeyRegistry()
        for i in seeds:
            registry.pin(key(i).key_id, key(i).secret)
        return registry

    def test_valid_frame_is_accepted(self) -> None:
        ing = Ingest(self._registry(1))
        wire = encode_signed(sign_event(event(), key(1)))
        self.assertEqual(ing.accept(wire, now=0), "new")

    def test_unpinned_key_is_rejected_enforced(self) -> None:
        # Sybil gate is CONSTRUCTION, not convention: an unpinned, self-minted
        # frame is rejected and never consumes replay/flood/corroboration state.
        ing = Ingest(self._registry(1))
        wire = encode_signed(sign_event(event(), key(99)))  # self-minted, not pinned
        replay_before = len(ing.replay)
        flood_before = len(ing.flood)
        corro_before = len(ing.corroboration)
        with self.assertRaises(IntegrityError):
            ing.accept(wire, now=0)
        self.assertEqual(len(ing.replay), replay_before)
        self.assertEqual(len(ing.flood), flood_before)
        self.assertEqual(len(ing.corroboration), corro_before)

    def test_duplicate_replay_is_benign(self) -> None:
        ing = Ingest(self._registry(1))
        wire = encode_signed(sign_event(event(), key(1)))
        self.assertEqual(ing.accept(wire, now=0), "new")
        self.assertEqual(ing.accept(wire, now=1), "duplicate")  # benign re-send

    def test_rotation_is_not_a_conflict(self) -> None:
        # A legitimate re-sign of the same event after key rotation is a
        # duplicate, not a forged conflict (this was the ReplayGuard bug).
        registry = self._registry(1)
        ing = Ingest(registry)
        ev = event()
        self.assertEqual(ing.accept(encode_signed(sign_event(ev, key(1))), now=0), "new")
        new_secret = bytes([7] * 32)
        registry.rotate(key(1).key_id, new_secret)
        resigned = encode_signed(sign_event(ev, KeyPair(key(1).key_id, new_secret)))
        self.assertEqual(ing.accept(resigned, now=1), "duplicate")

    def test_flood_denial_is_enforced(self) -> None:
        ing = Ingest(self._registry(1), flood=FloodGuard(window_s=60, limit=2))
        for _ in range(2):  # two distinct events from the same key
            self.assertEqual(ing.accept(encode_signed(sign_event(event(), key(1))), now=0), "new")
        with self.assertRaises(IntegrityError):  # third is over the per-key rate limit
            ing.accept(encode_signed(sign_event(event(), key(1))), now=0)


if __name__ == "__main__":
    unittest.main()
