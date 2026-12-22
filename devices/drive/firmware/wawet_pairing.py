"""BLE pairing and ownership policy for the Drive (ADR 0013/0014, requirement D07).

Car-stereo model (maintainer direction, 20 Dec 2026): several phones may be
paired (trusted) to one Drive, but only one is active at a time; the owner
chooses which by simply using it, and reconnection defaults to the last-active
phone. Pairing requires a deliberate button press that opens a short window; a
phone pairs inside the window and its owner key is pinned into the v2
``KeyRegistry`` (``wawet_sec``).

The pairing exchange is AUTHENTICATED (ADR 0014, after the 20 Dec 2026
adversarial review). The button+window alone only bounds *opportunity*; on its
own it let any in-range central re-declare an existing phone's public ``key_id``
and overwrite its secret. So:

* ``open_window`` issues a fresh random **window nonce**. A pair frame must carry
  the current nonce, so a credential captured in an earlier window cannot replay.
* Re-provisioning an existing ``key_id`` must carry a **proof** =
  ``HMAC(old_secret, PAIR_DOMAIN + nonce + key_id + new_secret)``, so an attacker
  who only knows the public ``key_id`` cannot hijack a trusted identity or swap a
  different secret under a captured proof.
* ``connect`` (session claim / handover / reconnect) requires a Drive-issued
  single-use **challenge** answered with ``HMAC(secret, CONNECT_DOMAIN +
  challenge)`` - possession of the public ``key_id`` is not identity.
* ``pair`` enforces a credential size + entropy floor and refuses ids that
  ``unpair`` tombstoned, so removing a phone is a durable exclusion.

MITM resistance comes from physical presence plus the button plus this
authenticated exchange - never from BLE "Just Works". This is the pure policy
core: it imports nothing board-specific and takes the trust anchor (``registry``)
and ``clock`` injected, so it is host-testable (``tests/test_wawet_pairing.py``)
exactly like ``wawet_app``'s app core. The button and the BLE GATT service are
hardware seams wired in later; nothing here touches the radio.

Session policy owned here:
* ``open_window`` / ``pairing_open`` / ``window_nonce`` - the button-gated window.
* ``pair`` - provision an owner key inside the window, bound to the window nonce.
* ``connect`` - an authenticated paired phone becomes the single active session.
* ``last_active`` - the reconnect default.
* ``unpair`` - drop a phone, retire its key and tombstone its id.
"""

from os import urandom

from wawet_sec import KEY_ID_SIZE, SECRET_SIZE, _compare_digest, _tag
from wawet_store import decode_state, encode_state

# Domain separators bind each proof to its own context, so a pairing proof can
# never be reused as a connect proof (or vice versa).
PAIR_DOMAIN = b"wawet.pair.proof/v1\0"
CONNECT_DOMAIN = b"wawet.connect.proof/v1\0"
CONFIRM_DOMAIN = b"wawet.pair.confirm/v1\0"
NONCE_SIZE = 8
CONFIRM_DIGITS = 6


class PairingError(ValueError):
    """A pairing or session operation is not permitted in the current state."""


def confirmation_number(secret, nonce):
    """A short, human-comparable number binding THIS pairing exchange.

    Numeric-comparison confirmation (maintainer design input, 20 Dec 2026, the
    way car stereos pair): the Drive and the phone each derive this number from
    the shared owner ``secret`` and the window ``nonce`` and show it; the owner
    confirms the two displays match. Domain-separated so a pair/connect proof can
    never be reused here, and bound to the nonce so the number is specific to this
    window - a captured exchange cannot be confirmed behind the owner's back.
    Returns an int in ``[0, 10**CONFIRM_DIGITS)``; display it zero-padded to
    ``CONFIRM_DIGITS`` digits. Its full MITM value depends on the secret staying
    secret (BLE link-layer encryption keeps it off the air - see ADR 0014).
    """
    if type(secret) is not bytes or len(secret) != SECRET_SIZE:
        raise PairingError("secret must be exactly %d bytes" % SECRET_SIZE)
    if type(nonce) is not bytes or len(nonce) != NONCE_SIZE:
        raise PairingError("nonce must be exactly %d bytes" % NONCE_SIZE)
    digest = _tag(secret, CONFIRM_DOMAIN + nonce)
    return int.from_bytes(digest[:4], "big") % (10**CONFIRM_DIGITS)


class PairingManager:
    """Pairing window, trusted-phone list and single-active session policy.

    ``registry`` is the v2 trust anchor (a ``wawet_sec.KeyRegistry``) that owner
    keys are pinned into and retired from; ``clock`` is a callable returning the
    current time in seconds (a MONOTONIC source on the device - see ADR 0014).
    ``window_seconds`` bounds how long a button-opened pairing window stays open;
    ``max_devices`` bounds the trusted-phone list (a handful of drivers, not
    thousands).
    """

    __slots__ = (
        "registry",
        "clock",
        "window_seconds",
        "max_devices",
        "_devices",
        "_active",
        "_last_active",
        "_window_until",
        "_window_nonce",
        "_connect_challenge",
        "_tombstones",
        "_store",
    )

    def __init__(self, registry, clock, window_seconds=30, max_devices=8, store=None):
        if window_seconds < 0:
            raise ValueError("window_seconds must be non-negative")
        if max_devices < 1:
            raise ValueError("max_devices must be positive")
        self.registry = registry
        self.clock = clock
        self.window_seconds = window_seconds
        self.max_devices = max_devices
        self._devices = {}  # key_id -> paired_at (insertion order = pairing order)
        self._active = None  # key_id of the active phone, or None
        self._last_active = None  # key_id of the last-active phone (reconnect default)
        self._window_until = None  # clock deadline of the open window, or None
        self._window_nonce = None  # fresh randomness per window (replay defence)
        self._connect_challenge = None  # single-use session-claim challenge
        self._tombstones = set()  # key_ids durably excluded by unpair
        self._store = store  # optional durable store (wawet_store); None = RAM only
        if store is not None:
            self._load()

    # --- persistence (NVS / flash): survive a reboot, stay paired ---

    def export_state(self):
        """A serialisable snapshot of the durable pairing state (wawet_store).

        Excludes the ephemeral slots: no active session, no open window, no
        pending connect challenge. The registry's pinned secrets and retired ids
        are included, so a restored Drive keeps verifying its phones.
        """
        secrets, retired = self.registry.export()
        return {
            "secrets": secrets,
            "retired": retired,
            "devices": list(self._devices.items()),
            "last_active": self._last_active,
            "tombstones": list(self._tombstones),
        }

    def import_state(self, state):
        """Restore durable state from :meth:`export_state` (wawet_store).

        The ephemeral slots stay closed: a restored Drive has no active session
        until a phone re-authenticates, and no open window until a button press.
        """
        self.registry.import_(state.get("secrets", []), state.get("retired", []))
        devices = state.get("devices", [])
        self._devices = {bytes(key_id): paired_at for key_id, paired_at in devices}
        self._last_active = state.get("last_active")
        self._tombstones = set(bytes(key_id) for key_id in state.get("tombstones", []))
        self._active = None

    def _save(self):
        if self._store is None:
            return
        self._store.write(encode_state(self.export_state()))

    def _load(self):
        if self._store is None:
            return
        data = self._store.read()
        if data is None:
            return
        try:
            self.import_state(decode_state(data))
        except (ValueError, KeyError, TypeError):
            # A corrupt or foreign blob must never brick the Drive: fall back to
            # a fresh (empty) state rather than propagating out of boot.
            self.registry.import_([], [])
            self._devices = {}
            self._last_active = None
            self._tombstones = set()
            self._active = None

    # --- pairing window (the deliberate button press) ---

    def open_window(self):
        """Open (or restart) the pairing window on a deliberate button press.

        Issues a fresh random nonce so a pair frame captured from an earlier
        window cannot be replayed into this one.
        """
        self._window_until = self.clock() + self.window_seconds
        self._window_nonce = urandom(NONCE_SIZE)

    def close_window(self):
        """Close the pairing window early (button released or cancelled)."""
        self._window_until = None
        self._window_nonce = None

    def pairing_open(self):
        """True while a button-opened window has not yet expired."""
        return self._window_until is not None and self.clock() < self._window_until

    def window_nonce(self):
        """The open window's nonce (the phone reads it to bind its pair frame)."""
        return self._window_nonce

    # --- pairing: provision an owner key inside the window ---

    @staticmethod
    def _check_credential(key_id, secret):
        # Size + entropy floor: a declared credential must be well-formed and the
        # secret must not be degenerate (all-equal bytes, or a short block repeated
        # to fill the credential - R3-10).
        if type(key_id) is not bytes or len(key_id) != KEY_ID_SIZE:
            raise PairingError("key_id must be exactly %d bytes" % KEY_ID_SIZE)
        if type(secret) is not bytes or len(secret) != SECRET_SIZE:
            raise PairingError("secret must be exactly %d bytes" % SECRET_SIZE)
        # A CSPRNG secret is never an exact repetition (probability ~2^-240 for a
        # 32-byte key), so this only refuses structured/low-entropy credentials and
        # passes real keys. block_len=1 subsumes the old all-equal-byte check.
        for block_len in (1, 2, 4, 8, 16):
            if len(secret) % block_len == 0:
                if secret[:block_len] * (len(secret) // block_len) == secret:
                    raise PairingError("secret has insufficient entropy")

    def pair(self, key_id, secret, nonce, proof, owner_confirmed=False):
        """Pin an owner key while the window is open; returns the ``key_id``.

        The open window is the physical-presence proof and the ``nonce`` binds the
        frame to this window (freshness). Re-provisioning an existing ``key_id``
        additionally requires ``proof`` = ``HMAC(old_secret, PAIR_DOMAIN + nonce +
        key_id + new_secret)``, proving the caller holds the phone's current
        secret and committing the proof to this exact re-provision - so a nearby
        attacker who only knows the public ``key_id`` cannot overwrite a trusted
        identity nor substitute a different secret under a captured proof. New
        keys need no proof (there is no old secret to prove);
        their freshness is the nonce. The window stays open for ``window_seconds``
        so several phones can pair in one button session up to ``max_devices``.

        Per-pairing owner confirmation (R3-04, 21 Dec 2026): ``owner_confirmed``
        must be True, and the caller sets it ONLY from the owner's explicit
        confirmation action for THIS pairing - on the Drive, the physical button
        press while the LE-SC numeric-comparison number is displayed (the harness
        gates ``gap_passkey`` on that press and clears the flag per connection).
        An open window bounds opportunity, it is not consent: without this check
        any in-range central could add itself during a window the owner opened
        for something else. The flag is caller state - clear it after every
        pairing attempt and on disconnect so one press never confirms two.
        """
        if not owner_confirmed:
            raise PairingError("owner confirmation required (button press)")
        if not self.pairing_open():
            raise PairingError("no open pairing window")
        if nonce is None or nonce != self._window_nonce:
            raise PairingError("stale or missing pairing nonce")
        self._check_credential(key_id, secret)
        if key_id in self._tombstones:
            raise PairingError("phone was removed; its id cannot be re-paired")
        if key_id in self._devices:
            # Re-provision: require proof of the OLD secret (defeats identity hijack).
            old = self.registry.trust(key_id)
            if old is None:
                raise PairingError("phone is paired but has no pinned secret")
            # Bind key_id + the NEW secret into the proof (round-2 review R2-02):
            # the proof commits to this exact re-provision, so a MITM cannot
            # substitute a different secret under a captured proof.
            expected = _tag(old, PAIR_DOMAIN + nonce + key_id + secret)
            if proof is None or not _compare_digest(expected, proof):
                raise PairingError("re-pair requires proof of the old secret")
            self.registry.pin(key_id, secret)  # refresh the secret under proof
            self._devices[key_id] = self.clock()
            self._save()
            return key_id
        # New key: the cap guards additions; the nonce already proved freshness.
        if len(self._devices) >= self.max_devices:
            raise PairingError("trusted-phone list is full")
        self.registry.pin(key_id, secret)
        self._devices[key_id] = self.clock()
        self._save()
        return key_id

    # --- session: one active phone, handover, last-active default ---

    def issue_connect_challenge(self):
        """Issue the single-use challenge a phone must answer to claim a session."""
        self._connect_challenge = urandom(NONCE_SIZE)
        return self._connect_challenge

    def connect(self, key_id, challenge, proof):
        """Make a paired phone the single active session; returns the ``key_id``.

        Authenticated: possession of the public ``key_id`` is not identity. The
        phone must answer a Drive-issued single-use ``challenge`` with ``proof`` =
        ``HMAC(secret, CONNECT_DOMAIN + challenge)``. A second paired phone
        answering takes over (the confirmed car-stereo handover default). The
        challenge is consumed on success, so a captured (challenge, proof) pair
        cannot be replayed. Connecting does not need an open window.
        """
        if (
            self._connect_challenge is None
            or challenge is None
            or challenge != self._connect_challenge
        ):
            raise PairingError("invalid or missing connect challenge")
        if key_id not in self._devices:
            raise PairingError("unknown phone: pair it first")
        secret = self.registry.trust(key_id)
        if secret is None:
            raise PairingError("phone has no pinned secret")
        expected = _tag(secret, CONNECT_DOMAIN + challenge)
        if proof is None or not _compare_digest(expected, proof):
            raise PairingError("connect proof invalid")
        self._active = key_id
        self._last_active = key_id
        self._connect_challenge = None  # single use
        self._save()
        return key_id

    def disconnect(self, key_id=None):
        """End the active session; the phone stays paired and last-active.

        ``key_id`` defaults to the current active phone. No-op if the named phone
        is not the active one, so a stale disconnect cannot drop a newer session.
        """
        target = self._active if key_id is None else key_id
        if target == self._active:
            self._active = None

    def active(self):
        """The active phone's ``key_id``, or None when nothing is connected."""
        return self._active

    def last_active(self):
        """The last-active phone's ``key_id`` (the reconnect default), or None."""
        return self._last_active

    def is_paired(self, key_id):
        """True if the phone is on the trusted list."""
        return key_id in self._devices

    def trusted(self):
        """The paired phones' ``key_id``\\ s, in pairing order."""
        return list(self._devices.keys())

    def unpair(self, key_id):
        """Remove a phone: drop it, retire its key and tombstone its id.

        The tombstone makes the exclusion durable: ``pair`` refuses a tombstoned
        ``key_id`` in any later window, so a removed or stolen phone cannot simply
        re-admit itself. Clears the active/last-active slots if the removed phone
        held them.
        """
        if key_id not in self._devices:
            raise PairingError("unknown phone")
        del self._devices[key_id]
        self.registry.retire(key_id)
        self._tombstones.add(key_id)
        if self._active == key_id:
            self._active = None
        if self._last_active == key_id:
            self._last_active = None
        self._save()
