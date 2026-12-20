"""BLE pairing and ownership policy for the Drive (ADR 0013, requirement D07).

Car-stereo model (maintainer direction, 20 Dec 2026): several phones may be
paired (trusted) to one Drive, but only one is active at a time; the owner
chooses which by simply using it, and reconnection defaults to the last-active
phone. Pairing requires a deliberate button press that opens a short window; a
phone pairs inside the window and its owner key is pinned into the v2
``KeyRegistry`` (``wawet_sec``). MITM resistance comes from physical presence
plus the button - never from BLE "Just Works" - and is a design target until
bench-proven (see the ADR 0013 revisit gate).

This is the pure policy core: it imports nothing board-specific and takes the
trust anchor (``registry``) and ``clock`` injected, so it is host-testable
(``tests/test_wawet_pairing.py``) exactly like ``wawet_app``'s app core. The
button and the BLE GATT service are hardware seams wired in later (the maintainer
confirmed the deliberate button press *is* the confirmation - no stationary/motion
check is needed); nothing here touches the radio.

Session policy owned here:
* ``open_window`` / ``pairing_open`` - the button-gated pairing window.
* ``pair`` - provision an owner key, only while the window is open.
* ``connect`` - a paired phone becomes the single active session; a second
  paired phone taking over is the handover default, confirmed by the maintainer
  (previous dropped).
* ``last_active`` - the reconnect default.
* ``unpair`` - drop a phone and retire its registry key.
"""


class PairingError(ValueError):
    """A pairing or session operation is not permitted in the current state."""


class PairingManager:
    """Pairing window, trusted-phone list and single-active session policy.

    ``registry`` is the v2 trust anchor (a ``wawet_sec.KeyRegistry``) that owner
    keys are pinned into and retired from; ``clock`` is a callable returning the
    current Unix time in seconds. ``window_seconds`` bounds how long a
    button-opened pairing window stays open; ``max_devices`` bounds the
    trusted-phone list (a handful of drivers, not thousands).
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
    )

    def __init__(self, registry, clock, window_seconds=30, max_devices=8):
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

    # --- pairing window (the deliberate button press) ---

    def open_window(self):
        """Open (or restart) the pairing window on a deliberate button press."""
        self._window_until = self.clock() + self.window_seconds

    def close_window(self):
        """Close the pairing window early (button released or cancelled)."""
        self._window_until = None

    def pairing_open(self):
        """True while a button-opened window has not yet expired."""
        return self._window_until is not None and self.clock() < self._window_until

    # --- pairing: provision an owner key inside the window ---

    def pair(self, key_id, secret):
        """Pin an owner key while the window is open; returns the ``key_id``.

        The open window is the physical-presence proof: pairing outside it is
        rejected. Pins the secret into the registry and records the phone. The
        window stays open for ``window_seconds``, so several phones can be
        paired in one button session up to ``max_devices``.
        """
        if not self.pairing_open():
            raise PairingError("no open pairing window")
        if len(self._devices) >= self.max_devices and key_id not in self._devices:
            raise PairingError("trusted-phone list is full")
        self.registry.pin(key_id, secret)
        self._devices[key_id] = self.clock()
        return key_id

    # --- session: one active phone, handover, last-active default ---

    def connect(self, key_id):
        """Make a paired phone the single active session; returns the ``key_id``.

        A second paired phone connecting takes over (the previous active phone is
        dropped, not queued - the proposed car-stereo handover default). An
        unpaired phone is rejected: pairing first is mandatory. Connecting does
        not need an open window - only provisioning does.
        """
        if key_id not in self._devices:
            raise PairingError("unknown phone: pair it first")
        self._active = key_id
        self._last_active = key_id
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
        """Remove a phone: drop it from the list and retire its registry key.

        Clears the active/last-active slots if the removed phone held them.
        """
        if key_id not in self._devices:
            raise PairingError("unknown phone")
        del self._devices[key_id]
        self.registry.retire(key_id)
        if self._active == key_id:
            self._active = None
        if self._last_active == key_id:
            self._last_active = None
