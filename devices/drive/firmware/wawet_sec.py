"""MicroPython port of the v2 authenticated event envelope.

Bit-exact with packages/wawet/security.py (CPython reference): HMAC-SHA256 over
DOMAIN + key_id + event_body, 86-byte v2 frame, pinned-key registry. Plain
classes because MicroPython has no dataclasses. Envelope + KeyRegistry only; the
ingest-side abuse guards (Replay/Flood/Corroboration) are desktop reference
concerns and are intentionally not ported to the device.
"""

import hashlib
from os import urandom

from wawet_proto import MAGIC, VERSION, ProtocolError, decode, encode

V2_MAGIC = b"\xa7\xe2"
V2_VERSION = 2
V2_KEY_ID_OFFSET = 3
V2_KEY_ID_LEN = 16
V2_BODY_OFFSET = V2_KEY_ID_OFFSET + V2_KEY_ID_LEN  # 19
V2_BODY_LEN = 35
V2_SIG_OFFSET = V2_BODY_OFFSET + V2_BODY_LEN  # 54
V2_SIG_LEN = 32
V2_SIZE = V2_SIG_OFFSET + V2_SIG_LEN  # 86

DOMAIN = b"wawet.event.sign/v2\0"
KEY_ID_SIZE = 16
SECRET_SIZE = 32
TAG_SIZE = 32

# MicroPython's hmac may not provide compare_digest; fall back to an explicit
# fixed-length XOR accumulation (fine for the pinned-local model; revisit for
# any adversarial-timing deployment).
try:
    from hmac import compare_digest as _compare_digest
except ImportError:

    def _compare_digest(a, b):
        if len(a) != len(b):
            return False
        acc = 0
        for x, y in zip(a, b):
            acc |= x ^ y
        return acc == 0


class IntegrityError(ValueError):
    """A signed frame fails its domain, key, or signature check."""


def _event_body(event):
    return encode(event)[3:]


def signed_message(key_id, event):
    return DOMAIN + key_id + _event_body(event)


def _hmac_sha256(key, message):
    # RFC 2104 HMAC-SHA256 using only hashlib: this MicroPython build ships no
    # hmac module. Bit-exact with hmac.new(key, message, sha256).digest().
    block = 64
    if len(key) > block:
        key = hashlib.sha256(key).digest()
    key = key + b"\x00" * (block - len(key))
    ipad = bytearray(block)
    opad = bytearray(block)
    for i in range(block):
        ipad[i] = key[i] ^ 0x36
        opad[i] = key[i] ^ 0x5C
    inner = hashlib.sha256(bytes(ipad) + message).digest()
    return hashlib.sha256(bytes(opad) + inner).digest()


def _tag(secret, message):
    return _hmac_sha256(secret, message)


class KeyPair:
    """A local signing identity: 16-byte key id plus pinned 32-byte secret."""

    __slots__ = ("key_id", "secret")

    def __init__(self, key_id, secret):
        if type(key_id) is not bytes or len(key_id) != KEY_ID_SIZE:
            raise IntegrityError("key_id must be exactly 16 bytes")
        if type(secret) is not bytes or len(secret) != SECRET_SIZE:
            raise IntegrityError("secret must be exactly 32 bytes")
        self.key_id = key_id
        self.secret = secret

    @classmethod
    def new(cls):
        return cls(urandom(KEY_ID_SIZE), urandom(SECRET_SIZE))

    def sign(self, message):
        return _tag(self.secret, message)


class SignedEvent:
    """A v1 event bound to a key id and a 32-byte local signature."""

    __slots__ = ("event", "key_id", "signature")

    def __init__(self, event, key_id, signature):
        if type(key_id) is not bytes or len(key_id) != KEY_ID_SIZE:
            raise IntegrityError("key_id must be exactly 16 bytes")
        if type(signature) is not bytes or len(signature) != TAG_SIZE:
            raise IntegrityError("signature must be exactly 32 bytes")
        self.event = event
        self.key_id = key_id
        self.signature = signature


def sign_event(event, key):
    return SignedEvent(event, key.key_id, key.sign(signed_message(key.key_id, event)))


def encode_signed(signed):
    body = _event_body(signed.event)
    if len(body) != V2_BODY_LEN:
        raise IntegrityError("embedded event body has the wrong length")
    return V2_MAGIC + bytes([V2_VERSION]) + signed.key_id + body + signed.signature


def decode_signed(payload):
    if type(payload) is not bytes or len(payload) != V2_SIZE:
        raise ProtocolError("expected exactly %d bytes" % V2_SIZE)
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
    """Bounded local trust anchor: a pinned key_id -> secret mapping."""

    def __init__(self, max_keys=4096):
        if max_keys < 1:
            raise ValueError("max_keys must be positive")
        self.max_keys = max_keys
        self._secrets = {}
        self._retired = set()

    def pin(self, key_id, secret):
        if len(self._secrets) >= self.max_keys and key_id not in self._secrets:
            raise IntegrityError("key registry is full")
        self._retired.discard(key_id)
        self._secrets[key_id] = secret

    def trust(self, key_id):
        return self._secrets.get(key_id)

    def is_known(self, key_id):
        return key_id in self._secrets

    def retire(self, key_id):
        self._secrets.pop(key_id, None)
        self._retired.add(key_id)

    def rotate(self, key_id, new_secret):
        if key_id not in self._secrets:
            raise IntegrityError("cannot rotate an unknown key")
        self._secrets[key_id] = new_secret

    def export(self):
        """A serialisable snapshot for persistence (see ``wawet_store``): the
        pinned ``(key_id, secret)`` pairs and the retired-id list."""
        return list(self._secrets.items()), list(self._retired)

    def import_(self, secrets, retired):
        """Restore state from :meth:`export`, replacing the current contents.

        Fail-closed on malformed credentials so a corrupt flash blob can never
        poison the trust anchor.
        """
        restored = {}
        for key_id, secret in secrets:
            if len(key_id) != KEY_ID_SIZE or len(secret) != SECRET_SIZE:
                raise IntegrityError("persisted credential has the wrong length")
            restored[bytes(key_id)] = bytes(secret)
        retired_ids = set()
        for key_id in retired:
            if len(key_id) != KEY_ID_SIZE:
                raise IntegrityError("persisted retired id has the wrong length")
            retired_ids.add(bytes(key_id))
        self._secrets = restored
        self._retired = retired_ids

    def __len__(self):
        return len(self._secrets)


def verify_signed(signed, registry):
    secret = registry.trust(signed.key_id)
    if secret is None:
        raise IntegrityError("unknown or retired key")
    expected = _tag(secret, signed_message(signed.key_id, signed.event))
    if not _compare_digest(expected, signed.signature):
        raise IntegrityError("signature mismatch")
    return True


def signature_valid(signed, registry):
    try:
        verify_signed(signed, registry)
    except IntegrityError:
        return False
    return True
