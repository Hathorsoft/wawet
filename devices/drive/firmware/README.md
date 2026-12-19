# Drive firmware groundwork — MicroPython protocol & auth port

Hardware-validated MicroPython port of the Wawet wire protocol: the v1
road-event envelope (`wawet_proto.py`) and the v2 authenticated envelope
(`wawet_sec.py`). This is the device-side half of the protocol — the building
blocks A04 (Standalone Drive integration) will run on the Heltec/ESP32-S3. It
is **not** complete Drive firmware: there is no radio bearer (muReticulum/RNS
wiring), GNSS, user interface, or power management here yet.

## Validation status (19 December 2026)

Bit-exact with the CPython reference (`packages/wawet/`) on all three Heltec
WiFi LoRa 32 boards (ESP32-S3, MicroPython v1.29.0), identified by
`machine.unique_id()`:

| Board | UID | Result |
|---|---|---|
| Wawet-7288 | d40592537288 | 7/7 checks, VECTORS bit-exact |
| Wawet-7954 | d40592537954 | 7/7 checks, VECTORS bit-exact |
| Wawet-7cf0 | 7c0c5f907cf0 | 7/7 checks, VECTORS bit-exact |

The on-device harness (`test_device_auth.py`) encodes two fixed events, prints
`VECTORS` lines, and runs seven self-contained security checks: v2 round-trip
verify, tampered-signature rejection, unpinned-key (Sybil) rejection, key
rotation (old key invalidated, new key verifies), key retirement (revoked), and
malformed-frame rejection. All pass on every board. The host cross-check
(`cpython_ref.py`) encodes the same events with the repo's real
`wawet.protocol`/`wawet.security`; the `VECTORS` lines are identical across
CPython and all three devices.

## Device constraint discovered

The board's MicroPython build **ships no `hmac` module**. HMAC-SHA256 is
therefore implemented manually per RFC 2104 over `hashlib.sha256`
(`_hmac_sha256` in `wawet_sec.py`), which is bit-exact with
`hmac.new(key, message, sha256).digest()`. Also noted on-device: the
`hashlib.sha256` object exposes `.digest()`/`.update()` (no `.hexdigest()`);
`bytes.hex()` is available.

## Reproduce

1. Upload to a board (one connection):
   `mpremote connect /dev/ttyACM<n> fs cp wawet_proto.py wawet_sec.py test_device_auth.py :`
2. Run on-device: `mpremote connect /dev/ttyACM<n> exec "import test_device_auth"`
3. Host reference: `python cpython_ref.py`
4. Diff the `VECTORS` lines from (2) and (3); they must match exactly.

The test key material is a public deterministic fixture (`bytes(range(...))`),
not a secret; it exists only so CPython and the device encode identical frames.