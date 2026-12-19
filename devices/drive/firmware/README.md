# Drive firmware groundwork — MicroPython protocol, auth & custom LoRa bearer

Hardware-validated MicroPython building blocks for the Wawet Drive on the
Heltec/ESP32-S3: the v1 road-event envelope (`wawet_proto.py`), the v2
authenticated envelope (`wawet_sec.py`), and a **custom LoRa bearer**
(`wawet_lora.py`) that replaces muReticulum/RNS for the MVP. This is device-side
groundwork, **not** complete Drive firmware: GNSS, user interface and power
management are still ahead (A04).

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

## Custom LoRa bearer (no muReticulum)

`wawet_lora.py` drives the SX1262 directly through the micropython-lib
`lora-sx126x` driver that already ships on the boards (`lib/lora`) — no
muReticulum, no RNS, no LXMF. It is a dull broadcast byte link (`send`/`poll`)
on the authorised bench profile (868.3 MHz, SF8/BW125, CR4-5, **5 dBm conducted
cap**), with listen-before-talk gating every transmit and bounded random
backoff, because the SX1262 is half-duplex. Authenticity stays in the v2
envelope (`wawet_sec.py`); the bearer adds no crypto of its own.

`test_lora_bearer.py` is the on-device bench harness: each board signs a
RoadEvent with a shared public bench key, broadcasts the 86-byte v2 frame 3×
(LBT-gated, after a random initial offset), and verifies every distinct peer
frame it hears. Validated 19 December 2026 on all three boards — a three-node
authenticated exchange delivered and verified **6/6** unique frames with zero
verify failures. A same-day adversarial review found the CRC-drop check tested
an attribute the driver never sets (`valid_crc` instead of `crc_error`), so the
first run's `crc_err=0` was a dead counter, not evidence of a clean channel;
after the fix a re-run's functional counter dropped one corrupt packet on each
of two boards while delivery stayed 6/6.

## Device constraint discovered

The board's MicroPython build **ships no `hmac` module**. HMAC-SHA256 is
therefore implemented manually per RFC 2104 over `hashlib.sha256`
(`_hmac_sha256` in `wawet_sec.py`), which is bit-exact with
`hmac.new(key, message, sha256).digest()`. Also noted on-device: the
`hashlib.sha256` object exposes `.digest()`/`.update()` (no `.hexdigest()`);
`bytes.hex()` is available.

## Reproduce

Protocol/auth checks (one board):

1. `mpremote connect /dev/ttyACM<n> fs cp wawet_proto.py wawet_sec.py test_device_auth.py :`
2. `mpremote connect /dev/ttyACM<n> exec "import test_device_auth"`
3. Host reference: `python cpython_ref.py`; diff the `VECTORS` lines — identical.

Custom bearer (all three boards, started roughly together):

1. `mpremote connect /dev/ttyACM<n> fs cp wawet_lora.py test_lora_bearer.py :`
2. Run `test_lora_bearer.py` on each board; each should report
   `verified=2 failed=0` (its two peers). `crc_err` counts corrupt packets
   correctly dropped and may be non-zero on a noisy bench — the v2 HMAC, not
   this counter, is the delivery proof.

The test key material is a public deterministic fixture (`bytes(range(...))`),
not a secret; it exists only so CPython and the device encode identical frames,
and so bench boards can verify each other.