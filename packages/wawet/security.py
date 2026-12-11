"""Authenticated version-2 event envelope and bounded abuse limits.

Experimental and transport-independent. The local signature is a keyed
HMAC-SHA256 over a domain-separated, key-bound message: it authenticates a
*known* (operator-pinned) key, which is a **pinned local signature**, not a
public trust system. Only keys pinned in a :class:`KeyRegistry` can sign
validly, so a self-minted key is rejected outright.

Every bound (key table, replay cache, rate window, corroboration) is finite
and driven by injected clocks so the simulator and tests stay deterministic
and reproducible. No third-party dependencies are used.

The :class:`Ingest` path is the single reference receiver: it enforces the
Sybil gate (pinned-key + signature verification) *before* the replay, flood,
and corroboration guards, so an unpinned, invalid, or forged frame is rejected
and never consumes guard state. That makes the guard layer construction, not
convention.
"""

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
from hmac import new as hmac_new
from os import urandom

from wawet.protocol import MAGIC, VERSION, ProtocolError, RoadEvent, decode, encode

# --- version 2 wire layout (86 bytes) ------------------------------------
V2_MAGIC = b"\xa7\xe2"
V2_VERSION = 2
V2_KEY_ID_OFFSET = 3
V2_KEY_ID_LEN = 16
V2_BODY_OFFSET = V2_KEY_ID_OFFSET + V2_KEY_ID_LEN  # 19
# event_id(16) + category(1) + lat(4) + lon(4) + heading(2) + created(4) + ttl(2) + radius(2)
V2_BODY_LEN = 35
V2_SIG_OFFSET = V2_BODY_OFFSET + V2_BODY_LEN  # 54
V2_SIG_LEN = 32
V2_SIZE = V2_SIG_OFFSET + V2_SIG_LEN  # 86

# --- signing scheme -------------------------------------------------------
# Domain separation: a fixed protocol-scoped prefix bound into every tag so a
# signature cannot be transplanted across protocols, versions, or key ids.
DOMAIN = b"wawet.event.sign/v2\0"
KEY_ID_SIZE = 16
SECRET_SIZE = 32
TAG_SIZE = 32
# Size note: the v2 frame is exactly 86 bytes (V2_SIZE below), smaller than the
# repo's grounded research-format maxima (293-byte binary, 309-byte CBOR, per
# docs/research/encoding-comparison.md). The RNS single-message budget itself
# is not yet specified (card 15, RNS transport) and the only documented MTU is
# BLE's ATT link (a different subsystem); a real budget must be verified on
# real hosts before any pilot. This module deliberately asserts no MTU.


class IntegrityError(ValueError):
    """A signed frame fails its domain, key, or signature check."""


def _event_body(event: RoadEvent) -> bytes:
    return encode(event)[3:]  # drop the 3-byte v1 magic+version header


def signed_message(key_id: bytes, event: RoadEvent) -> bytes:
    return DOMAIN + key_id + _event_body(event)


def _tag(secret: bytes, message: bytes) -> bytes:
    return hmac_new(secret, message, sha256).digest()


@dataclass(frozen=True)
class KeyPair:
    """A local signing identity: a 16-byte key id plus a pinned 32-byte secret."""

    key_id: bytes
    secret: bytes

    def __post_init__(self) -> None:
        if type(self.key_id) is not bytes or len(self.key_id) != KEY_ID_SIZE:
            raise IntegrityError("key_id must be exactly 16 bytes")
        if type(self.secret) is not bytes or len(self.secret) != SECRET_SIZE:
            raise IntegrityError("secret must be exactly 32 bytes")

    @classmethod
    def new(cls) -> "KeyPair":
        """Create a freshly random key pair using the stdlib CSPRNG (os.urandom)."""
        return cls(urandom(KEY_ID_SIZE), urandom(SECRET_SIZE))

    @classmethod
    def from_pinned(cls, key_id: bytes, secret: bytes) -> "KeyPair":
        """Wrap an operator-pinned key id and secret (validated for size)."""
        return cls(key_id, secret)

    def sign(self, message: bytes) -> bytes:
        return _tag(self.secret, message)


@dataclass(frozen=True)
class SignedEvent:
    """A v1 event bound to a key id and a 32-byte local signature."""

    event: RoadEvent
    key_id: bytes
    signature: bytes

    def __post_init__(self) -> None:
        if type(self.key_id) is not bytes or len(self.key_id) != KEY_ID_SIZE:
            raise IntegrityError("key_id must be exactly 16 bytes")
        if type(self.signature) is not bytes or len(self.signature) != TAG_SIZE:
            raise IntegrityError("signature must be exactly 32 bytes")


def sign_event(event: RoadEvent, key: KeyPair) -> SignedEvent:
    return SignedEvent(event, key.key_id, key.sign(signed_message(key.key_id, event)))


def encode_signed(signed: SignedEvent) -> bytes:
    body = _event_body(signed.event)
    if len(body) != V2_BODY_LEN:
        raise IntegrityError("embedded event body has the wrong length")
    return V2_MAGIC + bytes([V2_VERSION]) + signed.key_id + body + signed.signature


def decode_signed(payload: bytes) -> SignedEvent:
    if type(payload) is not bytes or len(payload) != V2_SIZE:
        raise ProtocolError(f"expected exactly {V2_SIZE} bytes")
    if payload[:2] != V2_MAGIC:
        raise ProtocolError("invalid version 2 magic")
    if payload[2] != V2_VERSION:
        raise ProtocolError("unsupported version 2 version")
    key_id = payload[V2_KEY_ID_OFFSET:V2_BODY_OFFSET]
    body = payload[V2_BODY_OFFSET:V2_SIG_OFFSET]
    signature = payload[V2_SIG_OFFSET : V2_SIG_OFFSET + V2_SIG_LEN]
    event = decode(MAGIC + bytes([VERSION]) + body)
    return SignedEvent(event, key_id, signature)


class KeyRegistry:
    """Bounded local trust anchor: a pinned key_id -> secret mapping.

    Only pinned keys can sign validly. Rotation replaces the secret under the
    same key id; retiring revokes it. A full registry refuses new pins.
    """

    def __init__(self, max_keys: int = 4096) -> None:
        if max_keys < 1:
            raise ValueError("max_keys must be positive")
        self.max_keys = max_keys
        self._secrets: dict[bytes, bytes] = {}
        self._retired: set[bytes] = set()

    def pin(self, key_id: bytes, secret: bytes) -> None:
        if len(self._secrets) >= self.max_keys and key_id not in self._secrets:
            raise IntegrityError("key registry is full")
        self._retired.discard(key_id)
        self._secrets[key_id] = secret

    def trust(self, key_id: bytes) -> bytes | None:
        return self._secrets.get(key_id)

    def is_known(self, key_id: bytes) -> bool:
        return key_id in self._secrets

    def retire(self, key_id: bytes) -> None:
        self._secrets.pop(key_id, None)
        self._retired.add(key_id)

    def rotate(self, key_id: bytes, new_secret: bytes) -> None:
        if key_id not in self._secrets:
            raise IntegrityError("cannot rotate an unknown key")
        self._secrets[key_id] = new_secret

    def __len__(self) -> int:
        return len(self._secrets)


def verify_signed(signed: SignedEvent, registry: KeyRegistry) -> bool:
    """Verify a local signature against a pinned key. Raises IntegrityError.

    A self-minted (unpinned) key is rejected here - this is the primary
    Sybil gate in the pinned-local model. Returns True on a valid tag.
    """
    secret = registry.trust(signed.key_id)
    if secret is None:
        raise IntegrityError("unknown or retired key")
    expected = _tag(secret, signed_message(signed.key_id, signed.event))
    if not compare_digest(expected, signed.signature):
        raise IntegrityError("signature mismatch")
    return True


def signature_valid(signed: SignedEvent, registry: KeyRegistry) -> bool:
    """True if ``signed`` verifies under ``registry``; False otherwise (no raise)."""
    try:
        verify_signed(signed, registry)
    except IntegrityError:
        return False
    return True


class ReplayGuard:
    """Bounded per-event-id replay and canonical-body-conflict guard.

    ``accept`` returns ``"new"`` for an unseen id, ``"duplicate"`` for the
    same id with the same canonical event body (a replay, including a
    legitimate re-sign after key rotation), and ``"conflict"`` for the same id
    with a different canonical body (a forged re-claim). Identity is the
    canonical v1 event body, NOT the signed wire, so key rotation is not
    misread as a forgery. Entries are evicted on a bounded LRU and can be
    pruned by event expiry.
    """

    def __init__(self, max_entries: int = 4096) -> None:
        if max_entries < 1:
            raise ValueError("max_entries must be positive")
        self.max_entries = max_entries
        self._seen: dict[bytes, tuple[bytes, int]] = {}
        self._order: deque[bytes] = deque()

    def accept(self, event: RoadEvent) -> str:
        event_id = event.event_id
        body = _event_body(event)  # canonical identity (event id + content)
        entry = self._seen.get(event_id)
        if entry is not None:
            return "duplicate" if entry[0] == body else "conflict"
        self._seen[event_id] = (body, event.expires_at)
        self._order.append(event_id)
        while len(self._order) > self.max_entries:
            evicted = self._order.popleft()
            self._seen.pop(evicted, None)
        return "new"

    def prune(self, now: int) -> int:
        removed = 0
        for event_id, (_, expires_at) in list(self._seen.items()):
            if now >= expires_at:
                self._seen.pop(event_id, None)
                removed += 1
        return removed

    def __len__(self) -> int:
        return len(self._seen)


class FloodGuard:
    """Bounded per-key sliding-window rate limit (deny over the window)."""

    def __init__(
        self,
        window_s: int = 60,
        limit: int = 120,
        max_keys: int = 4096,
        clock: Callable[[], int] | None = None,
    ) -> None:
        if window_s < 1 or limit < 1 or max_keys < 1:
            raise ValueError("positive window, limit and max_keys required")
        self.window_s = window_s
        self.limit = limit
        self.max_keys = max_keys
        self.clock = clock if clock is not None else (lambda: 0)
        self._hits: dict[bytes, deque[int]] = {}
        self._key_order: deque[bytes] = deque()

    def admit(self, key_id: bytes, now: int | None = None) -> bool:
        t = self.clock() if now is None else now
        window = self._hits.get(key_id)
        if window is None:
            window = deque()
            self._hits[key_id] = window
            self._key_order.append(key_id)
            while len(self._key_order) > self.max_keys:
                evicted = self._key_order.popleft()
                self._hits.pop(evicted, None)
        while window and window[0] <= t - self.window_s:
            window.popleft()
        if len(window) >= self.limit:
            return False
        window.append(t)
        return True

    def __len__(self) -> int:
        return len(self._hits)


class CorroborationTracker:
    """Bounded corroboration of an event by independent pinned keys.

    The score of an event is the sum of a bounded per-key weight across the
    distinct keys that independently observed it, capped at ``max_score``.
    Each key's weight ramps from ``fresh_weight`` to ``weight_cap`` over
    ``fresh_window_s`` (maturity): a brand-new key weighs a little less than an
    established one. A key appears once per event, so replay of the same
    observation adds nothing.

    Corroboration is deliberately *not* a function of a key's past activity or
    report volume: otherwise one long-lived key would out-weigh many
    independent first responders, inverting the meaning of corroboration. A
    single key is a bounded floor, not corroboration in the strong sense; see
    ADR 0009's revisit gate (adversarial calibration before any score is
    surfaced).
    """

    def __init__(
        self,
        max_distinct: int = 512,
        max_keys: int = 4096,
        fresh_window_s: int = 300,
        fresh_weight: float = 0.3,
        weight_cap: float = 1.0,
        max_score: float = 4.0,
    ) -> None:
        if max_distinct < 1 or max_keys < 1:
            raise ValueError("positive caps required")
        self.max_distinct = max_distinct
        self.max_keys = max_keys
        self.fresh_window_s = fresh_window_s
        self.fresh_weight = fresh_weight
        self.weight_cap = weight_cap
        self.max_score = max_score
        self._key_first_seen: dict[bytes, int] = {}
        self._event_keys: dict[bytes, set[bytes]] = {}
        self._distinct_order: deque[bytes] = deque()

    def _weight(self, key_id: bytes, now: int) -> float:
        first = self._key_first_seen.get(key_id)
        if first is None:
            return 0.0
        age = max(0, now - first)
        ramp = age / self.fresh_window_s * (self.weight_cap - self.fresh_weight)
        return min(self.weight_cap, self.fresh_weight + ramp)

    def observe(self, key_id: bytes, event_id: bytes, now: int) -> None:
        if key_id not in self._key_first_seen:
            # Bounded: a true no-op when there is no room for a new key, so a
            # distinct-event flood cannot leak event slots or evict real
            # corroborations while the key table is full.
            if len(self._key_first_seen) >= self.max_keys:
                return
            self._key_first_seen[key_id] = now
        if event_id not in self._event_keys:
            self._event_keys[event_id] = set()
            self._distinct_order.append(event_id)
            while len(self._distinct_order) > self.max_distinct:
                evicted = self._distinct_order.popleft()
                self._event_keys.pop(evicted, None)
        self._event_keys[event_id].add(key_id)

    def score(self, event_id: bytes, now: int) -> float:
        keys = self._event_keys.get(event_id)
        if not keys:
            return 0.0
        total = sum(self._weight(key_id, now) for key_id in keys)
        return min(self.max_score, total)

    def __len__(self) -> int:
        return len(self._event_keys)


class Ingest:
    """One enforced reference ingest path over the pinned guards.

    Order is fixed and the Sybil gate is applied FIRST: decode the frame, then
    verify the pinned key and signature (raising on any failure), and only then
    apply the flood, replay, and corroboration guards. This makes the guard
    layer construction, not convention: an unpinned, self-minted, or invalid
    frame is rejected before it can consume replay, flood, or corroboration
    state.

    Returns ``"new"`` or ``"duplicate"`` for accepted frames; raises
    ``IntegrityError`` (Sybil / signature / flood / replay conflict) or
    ``ProtocolError`` (malformed frame).
    """

    def __init__(
        self,
        registry: KeyRegistry,
        replay: ReplayGuard | None = None,
        flood: FloodGuard | None = None,
        corroboration: CorroborationTracker | None = None,
    ) -> None:
        self.registry = registry
        self.replay = replay if replay is not None else ReplayGuard()
        self.flood = flood if flood is not None else FloodGuard()
        self.corroboration = corroboration if corroboration is not None else CorroborationTracker()

    def accept(self, payload: bytes, now: int) -> str:
        signed = decode_signed(payload)  # 1. wire format
        verify_signed(signed, self.registry)  # 2. Sybil gate + signature (enforced)
        if not self.flood.admit(signed.key_id, now):  # 3. per-key rate
            raise IntegrityError("flood limit exceeded")
        verdict = self.replay.accept(signed.event)  # 4. replay identity
        if verdict == "conflict":
            raise IntegrityError("replay conflict")
        self.corroboration.observe(signed.key_id, signed.event.event_id, now)  # 5. corroborate
        return verdict
