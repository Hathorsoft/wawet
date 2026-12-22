"""Persistence seam for the Drive's durable pairing state (NVS / flash).

Owner credentials and the trusted-phone list live in RAM by default, so a reboot
would forget every pairing and the owner would have to re-confirm from scratch.
The car-stereo model expects the opposite: pair once, stay paired. This module
provides a small, injectable persistence seam so ``wawet_pairing.PairingManager``
(and the ``wawet_sec.KeyRegistry`` secrets it pins) can be snapshotted to flash
and restored on boot.

Design (dependency-free, MicroPython-safe, I/O injected):
* State is serialised to a simple line-based text blob with hex-encoded key ids
  and secrets - no pickle, no struct, nothing that varies between builds.
* A store is any object with ``read() -> bytes | None`` and ``write(data)``.
  ``MemoryStore`` is the host-test/reference backend; ``FileStore`` is the board
  backend (a single flash file). Wiring a real NVS/flash store is a board concern.
* ``encode_state``/``decode_state`` convert the pairing-state dict to/from bytes;
  ``decode_state`` raises ``ValueError`` on anything corrupt or foreign so the
  caller can fail safe to a fresh state instead of bricking the Drive.

The state dict has the shape::

    {
        "secrets": [(key_id, secret), ...],      # pinned owner credentials
        "retired": [key_id, ...],                # retired key ids
        "devices": [(key_id, paired_at), ...],   # trusted phones, pairing order
        "last_active": key_id | None,            # reconnect default
        "tombstones": [key_id, ...],             # durably excluded ids
    }

Security note: secrets are stored in the clear on flash. That is the accepted
MVP/bench tradeoff (pre-provisioned bench keys; reading them requires physical
access to the flash). Production should pair this with ESP32 flash encryption or
a provisioning model that never persists raw owner secrets - a separate decision.
"""

_HEX = "0123456789abcdef"


def _hex(data):
    out = []
    for byte in data:
        out.append(_HEX[byte >> 4])
        out.append(_HEX[byte & 0x0F])
    return "".join(out)


def _unhex(text):
    if len(text) % 2:
        raise ValueError("hex string has odd length")
    out = bytearray(len(text) // 2)
    for i in range(len(text) // 2):
        hi = _HEX.index(text[2 * i].lower())
        lo = _HEX.index(text[2 * i + 1].lower())
        out[i] = (hi << 4) | lo
    return bytes(out)


class MemoryStore:
    """In-memory store: the host-test and reference backend."""

    def __init__(self):
        self._data = None

    def read(self):
        return self._data

    def write(self, data):
        self._data = bytes(data)


class FileStore:
    """Board backend: one flash file. ``read()`` returns None when absent."""

    def __init__(self, path):
        self.path = path

    def read(self):
        try:
            with open(self.path, "rb") as handle:
                return handle.read()
        except OSError:
            return None

    def write(self, data):
        with open(self.path, "wb") as handle:
            handle.write(bytes(data))


def encode_state(state):
    """Serialise a pairing-state dict to the flash blob (module docstring)."""
    lines = ["WAWET-PAIR-1"]
    for key_id, secret in state.get("secrets", []):
        lines.append("S " + _hex(key_id) + " " + _hex(secret))
    for key_id in state.get("retired", []):
        lines.append("R " + _hex(key_id))
    for key_id, paired_at in state.get("devices", []):
        lines.append("D " + _hex(key_id) + " " + str(int(paired_at)))
    last_active = state.get("last_active")
    if last_active is not None:
        lines.append("L " + _hex(last_active))
    for key_id in state.get("tombstones", []):
        lines.append("T " + _hex(key_id))
    return ("\n".join(lines) + "\n").encode("ascii")


def decode_state(data):
    """Parse a flash blob back into a pairing-state dict.

    Raises ``ValueError`` on a corrupt, truncated or foreign blob so the caller
    can fail safe to a fresh state.
    """
    if isinstance(data, (bytes, bytearray)):
        text = bytes(data).decode("ascii")
    else:
        text = data
    lines = text.split("\n")
    if not lines or lines[0] != "WAWET-PAIR-1":
        raise ValueError("not a Wawet pairing-state blob")
    state = {
        "secrets": [],
        "retired": [],
        "devices": [],
        "last_active": None,
        "tombstones": [],
    }
    for line in lines[1:]:
        if not line:
            continue
        tag, _, rest = line.partition(" ")
        if tag == "S":
            key_hex, _, secret_hex = rest.partition(" ")
            state["secrets"].append((_unhex(key_hex), _unhex(secret_hex)))
        elif tag == "R":
            state["retired"].append(_unhex(rest))
        elif tag == "D":
            key_hex, _, paired_at = rest.partition(" ")
            state["devices"].append((_unhex(key_hex), int(paired_at)))
        elif tag == "L":
            state["last_active"] = _unhex(rest)
        elif tag == "T":
            state["tombstones"].append(_unhex(rest))
        else:
            raise ValueError("unknown record tag in pairing-state blob")
    return state
