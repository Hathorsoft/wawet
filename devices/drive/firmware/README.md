# Drive firmware groundwork — MicroPython protocol, auth & custom LoRa bearer

Hardware-validated MicroPython building blocks for the Wawet Drive on the
Heltec/ESP32-S3: the v1 road-event envelope (`wawet_proto.py`), the v2
authenticated envelope (`wawet_sec.py`), a **custom LoRa bearer**
(`wawet_lora.py`) that replaces muReticulum/RNS for the MVP, and the **Drive app
core** (`wawet_app.py`) that ties them into the board-side event loop. This is
device-side groundwork and a scaffold, **not** complete Drive firmware: the
GPS/NMEA receive core is pre-built (below), but GNSS integration, user
interface, power management and BLE are still ahead (A04).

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

## Drive app core (scaffold)

`wawet_app.py` ties the building blocks into the board-side event loop: it
pulls frames from the bearer (`poll()`), verifies each against the pinned-key
registry over the v2 envelope (unverified frames are rejected outright), applies
the ingest guards modelled on the host `Vehicle` pipeline (rate limit, expiry,
future-dated, duplicate/id-conflict, capacity), and reports by signing a v1
`RoadEvent` from the location seam + clock. The bearer is a pull interface, so
the app is a poll loop rather than the host transport's subscribe/push model.

Hardware still blocked behind A04 prerequisites sits behind injected seams so
the core stays host-testable: the location source (GNSS vs phone, card 06) is an
agnostic `LocationProvider` whose `NoLocation` default withholds reports when
there is no fresh fix (D03); tactile UI, power and BLE (cards 10, 11, 16) are
documented future seams, not pre-committed.

Validated 19 December 2026:

- **Host**: `tests/test_wawet_app_host.py` (24 tests) exercises every guard, the
  v2 reject path, D03 withholding, report round-trip, poll loop and close under
  CPython.
- **On-device**: `test_app_core.py` re-runs the core guards against a stub
  bearer on a Heltec (no radio) — **12/12 PASS** on Wawet-7288
  (`DEVICE_TEST_EXIT 0`).
- **Integration**: `integration_smoke.py` is a receive-only smoke that wired
  `DriveApp` to the real SX1262 bearer (`RADIO_UP`, 10 polls,
  `INTEGRATION_SMOKE_OK`) with no crash; live frame reception needs a
  transmitter and is covered by the bearer exchange.

This is a scaffold: GNSS integration, tactile UI, power and BLE are still ahead
(A04); the location/time source is settled (ADR 0012 — best-of-both onboard
GNSS + phone, see the Location hybrid section below) with the receive core
pre-built below.

## Location hybrid (best-of-both GNSS + phone)

`wawet_location.py` implements the ADR 0012 best-of-both location decision: the
Drive uses both its onboard GNSS and a paired phone's location, adopting whichever
has the best available fix. It sits behind the app core's agnostic
`LocationProvider` seam, so `DriveApp` needs no edit - pass a `LocationSelector`
as the app's `location`.

* `GnssLocationProvider` ages the `wawet_gps.NmeaParser` fix against the injected
  clock (D03: a stale fix is withheld) and honours the parser's `fresh` gate.
* `PhoneLocationProvider` holds the latest phone-supplied fix - the seam BLE op
  0x03 ("supply fresh location/time") will call - aged against the clock.
* `LocationSelector` returns the first fresh fix in preference order (GNSS first:
  a fresh GNSS fix is the more accurate standalone source), so the phone covers
  the indoor / vehicle-blocked cases and a report is withheld when neither source
  is fresh (D03).

Pure Python (no board imports): host-tested by `tests/test_wawet_location_host.py`
(20 tests). Board integration (feeding NMEA from the UART into the parser and
wiring the selector into the running app) and the op-0x03 wire body land with the
module's physical validation (card 06) and the BLE control path; no onboard fix
has been acquired on hardware yet (sky view), so the GNSS source is
host-validated only for now.

## Pairing-state persistence (NVS / flash)

`wawet_store.py` is the durability seam behind `wawet_pairing.PairingManager`:
owner credentials and the trusted-phone list are snapshotted to a store and
restored on boot, so a reboot keeps the owner paired (the car-stereo promise)
instead of forgetting every pairing. `PairingManager` takes an optional `store`
(a `read()`/`write()` object) and saves after every durable change (pair,
connect, unpair); `KeyRegistry` gained `export()`/`import_()` so the pinned
secrets ride along.

* `encode_state`/`decode_state` serialise the pairing state to a simple
  line-based text blob (hex key ids/secrets) - no pickle, no struct.
* `MemoryStore` is the host-test backend; `FileStore` is the board backend (one
  flash file). A corrupt or foreign blob fails safe to a fresh state, never
  bricks the Drive.
* The ephemeral slots (active session, open window, connect challenge) are
  deliberately **not** persisted: a restored Drive has no session until a phone
  re-authenticates.

Security note: secrets are stored in the clear on flash - the accepted MVP/bench
tradeoff (reading them needs physical flash access). Production should pair this
with ESP32 flash encryption or a provisioning model that never persists raw owner
secrets. Board wiring (a `FileStore` in the running app) lands with the
production BLE/pairing firmware; host-tested by
`tests/test_wawet_store_host.py` (15 tests).

## GPS/NMEA receive core (pre-built; module fitted 21 December, reception proven)

`wawet_gps.py` is a dependency-free NMEA-0183 receive core for the card 06
location spike: it parses GGA/RMC/ZDA from any talker (GP/GN/GL/BD/QZ),
verifies checksums, converts coordinates to the repo's e5 convention, computes
UTC epoch seconds with pure integer arithmetic, and exposes a `GpsFix` that
duck-types `wawet_app.Fix`. `GpsFix.fresh` is the D03 gate in NMEA terms —
RMC status 'A' plus coordinates plus a time; without it a report is withheld,
and the parser never invents a position or time. The module is pure Python
(no board imports), host-tested under CPython and run unchanged on the board.

`test_gps_spike.py` is the receive-only on-device bench harness: UART on the
V4.3 GNSS pins (board RX GPIO39 <- module TX; the board TX net is GPIO38 and
idles high — the datasheet's GNSS_RX/GNSS_TX labels are module-pin
perspective), 9600 8N1 default; bring-up drives VGNSS_Ctrl (GPIO34) low
(power), pulses RST_GPS (GPIO42) low then holds it high (run), and holds
WAKE_UP (GPIO40) high (force wake), per Heltec's factory test + Meshtastic's
heltec_v4 variant. It
observes for 45 s (covers vendor cold-start TTFF), prints sentence stats, the
fix, and recent raw sentences, and completes with `DEVICE_TEST_EXIT 0` — a
dry run with nothing connected is expected and harmless. No RF is emitted and
nothing is flashed, so it needs no authorisation.

Status (19 December 2026): an independent adversarial review returned
fail-closed and every finding is remediated — the bench harness now drives
VGNSS_Ctrl active-LOW (it had been driving it high, which would have left the
module unpowered on the bench), and the parser rejects non-finite or
out-of-range coordinates, clears stale time/date on malformed fields, validates
day-per-month (leap-aware), and gates freshness against a receiver-declared GGA
no-fix. Host-tested — `tests/test_wawet_gps_host.py` (39 tests: the original 29
plus 10 regression pins, one per review fix) — all green under the repo gate
(199 tests). On-device: the dry run passed on Wawet-7288 (`DEVICE_TEST_EXIT 0`)
and parse validation (`test_gps_parse.py`) passes 23/23 on the board under
MicroPython v1.29, including the new inf/range/GGA-contradiction checks.
Real-module evidence: the Lobamop L76K four-pack arrived early and was fitted
to the boards' dedicated GNSS ports on 21 December; reception is proven on
hardware (4,170 bytes / 150 sentences in 15 s at 9600 on GPIO39 after the
RX-pin correction — an earlier spike listened on GPIO38, the board TX net, and
saw nothing). The module's `$GPTXT ... ANTENNA OPEN` message is expected and
inert: the L76K carrier has an integrated passive ceramic patch antenna, and
Quectel confirms passive antennas are not detectable (antenna detection
measures VDD_RF current, which is zero for a passive antenna), so it is not a
fault. TTFF/fix-validity/accuracy measurement (card 06) is underway via a
10-minute acquisition run; sky view governs fix timing, not antenna mating
(see `docs/research/gnss-module-candidates.md`, ADR 0012).
App-core integration (a `LocationProvider` adapter over `NmeaParser`) is
deliberately deferred until the module is physically validated.

## BLE control channel (bench-proven stubs)

`test_ble_periph.py` and `test_ble_central.py` are board-to-board GATT bench
stubs, not deployed firmware. A Drive peripheral stub and a central stub ran on
two Heltecs and exchanged a framed command/result — advertise, scan, connect,
discover, write-with-response and notify — on 19 December 2026, proving the BLE
control-channel mechanics with no phone and no `aioble`. The pairing/session
policy core now exists (`wawet_pairing.py`, ADR 0013, below); BLE hardware and
app integration remain ahead (A04). See `devices/drive/docs/ble-gatt.md` for the
GATT design and the bench verdict.

## BLE pairing & ownership core — authenticated (ADR 0013/0014)

`wawet_pairing.py` is the pure-Python pairing/session policy core for D07
(ADR 0013 car-stereo model; ADR 0014 authenticated exchange after the 20 Dec 2026
adversarial review): several phones may be paired to one Drive but only one is
active at a time. A deliberate button press opens a short pairing window
(`open_window`/`pairing_open`) and issues a fresh nonce; a phone pairs inside it
(`pair`) — its pair frame must carry the current nonce, re-provisioning an existing
`key_id` requires a proof of the old secret, and the owner key is pinned into the
`wawet_sec` `KeyRegistry`. `connect` makes a paired phone the single active
session, but only by answering a Drive-issued single-use challenge with an HMAC
under the paired secret (a second paired phone takes over — the confirmed handover
default); `last_active` is the reconnect default; `unpair` retires the key and
tombstones its `key_id` so it cannot re-admit itself. MITM resistance comes from
physical presence, the button and this authenticated exchange — not BLE "Just
Works"; a maintainer-proposed numeric-comparison confirmation (the Heltec OLED and
the phone show the same number) is future work.

The module imports nothing board-specific (registry + clock injected), so it is
host-testable exactly like the app core: `tests/test_wawet_pairing.py` (50 tests)
covers the window, nonce freshness, authenticated pair/connect, handover,
last-active default, the credential entropy floor, unpair/tombstone, the
numeric-comparison derivation, and one regression pin per remediated adversarial
finding.

The button and BLE GATT service are hardware seams (the maintainer confirmed the
deliberate button press *is* the confirmation — no stationary/motion check is
needed). The on-device bench harnesses prove the authenticated flow board-to-board:
`test_ble_pairing_periph.py` (Drive role) and `test_ble_pairing_central.py` (phone
role) — the central reads the window nonce from the Drive, sends the 56-byte
nonce-bound credential (key_id + secret + nonce) as a fragmented write the
peripheral reassembles, then pins the key and opens the active session
(`PERIPH_PAIRED … active True`, 20 Dec 2026). The harness opens the window
programmatically; the physical GPIO button is the next wiring step. The rejection
paths are proven too: `test_ble_pairing_neg_periph.py` /
`test_ble_pairing_neg_central.py` show pairing outside the window (`0x01`), prep
(`0x00`), stale-nonce rejection (`0x04`) and a malformed short pair frame (`0x03`)
each rejected board-to-board (20 Dec 2026, `NEG_DONE all_ok True`). A MicroPython
incompatibility surfaced by the first hardware run (`bytes.count(int)` in the
entropy floor) was fixed and re-verified.

Since 21 Dec 2026 the pair exchange also rides a **BLE LE Secure Connections
encrypted link** (R2-01): the peripheral tracks link encryption and refuses a pair
frame over a cleartext link with status `0x05`; the central pairs before any GATT
traffic. Proven both ways — encrypted → paired (`0x00`); cleartext → rejected
(`0x05`, via `test_ble_enc_neg_central.py`, `BLE_ENC_NEG_EXIT 0`). The bench pairs
Just Works (board-to-board numeric comparison is blocked by a central-role quirk);
the product pairs authenticated via the phone. Bonded-key persistence (NVS) is the
remaining step before field deployment.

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

Drive app core (one board, no radio):

1. `mpremote connect /dev/ttyACM<n> fs cp wawet_app.py wawet_proto.py wawet_sec.py test_app_core.py :`
2. `mpremote connect /dev/ttyACM<n> exec "import test_app_core"` — expect 12/12
   PASS and `DEVICE_TEST_EXIT 0`.

GPS/NMEA spike (one board, receive-only — no RF, not a flash):

1. `mpremote connect /dev/ttyACM<n> fs cp wawet_gps.py test_gps_spike.py :`
2. `mpremote connect /dev/ttyACM<n> exec "import test_gps_spike"` — expect
   `GPS_SPIKE_START`, stats, `GPS_SPIKE_DONE` and `DEVICE_TEST_EXIT 0`. With
   no module fitted, `seen=0` is the expected dry run; with an L76K fitted,
   expect sentences at 9600 (the module emits `$GPTXT ... ANTENNA OPEN`, which
   is expected and inert with its integrated passive antenna).

App-core integration smoke (one board, receive-only — no RF, not a flash):

1. `mpremote connect /dev/ttyACM<n> fs cp wawet_app.py wawet_proto.py wawet_sec.py wawet_lora.py integration_smoke.py :`
2. `mpremote connect /dev/ttyACM<n> exec "import integration_smoke"` — expect
   `RADIO_UP`, `POLLED 10` and `INTEGRATION_SMOKE_OK`.

Location hybrid (host-only; no board harness yet):

1. Covered by the repo gate: `python -m unittest tests.test_wawet_location_host`
   (20 tests). The hybrid is pure Python behind the app's `LocationProvider`
   seam; board integration (UART feed + running-app wiring) lands with the
   module's physical validation (card 06).

Pairing-state persistence (host-only):

1. `python -m unittest tests.test_wawet_store_host` (15 tests) - covered by the
   repo gate. Serialisation round-trip, fail-safe on corrupt blobs, and the
   end-to-end "pair once, stay paired across a reboot" restore. Board `FileStore`
   wiring lands with the production BLE/pairing firmware.

The test key material is a public deterministic fixture (`bytes(range(...))`),
not a secret; it exists only so CPython and the device encode identical frames,
and so bench boards can verify each other.
## Three-board Drive demo

The A04 bench runner uses synthetic coordinates and the existing LoRa bearer.
Only A can be armed. The PRG button sends a generic road hazard and the OLED
reports the send result. B is 111 m south of A facing north. In separate passes,
C is either next to B facing south or over 3 km away. The report radius is
1.5 km and its lifetime is 15 seconds. All compatible in-range boards can
receive the frame. The OLED only presents relevant, unexpired reports.

1. On the stationary reviewed bench setup, copy the runner and its modules
   to each board from this directory. Use each board's actual serial port.

   ```sh
   mpremote connect PORT fs cp three_board_demo.py wawet_ui.py wawet_display.py wawet_app.py wawet_proto.py wawet_sec.py wawet_lora.py :
   ```

2. Synchronize the boards' UTC clocks using `mpremote connect PORT rtc --set`
   on each board. The runner takes event timestamps from the board clock.
   Start B and C in separate sessions, checking their `READY` timestamps.

   ```sh
   mpremote connect B_PORT exec "from three_board_demo import run; run('B')"
   mpremote connect C_PORT exec "from three_board_demo import run; run('C_opposite')"
   ```

3. Start the sender and wait for `READY` on all three boards before pressing
   and holding A's PRG button once.

   ```sh
   mpremote connect A_PORT exec "from three_board_demo import run; run('A', transmit=True)"
   ```

4. Record A's send feedback and final `sent` counter, B's alert and return to
   `No alerts` after expiry, and C's unchanged OLED with a positive receive
   counter. Repeat with C in role `C_far`. Run A in role `A_stale` without
   transmit arming and verify that a press shows `No fix: withheld` with a
   zero send count. The runs stop after 90 seconds by default.

The host regression test in `tests/test_wawet_ui_host.py` passes the encoded
report between all three real application instances over queue-backed radios.
It also checks movement into relevance and duplicate and expired delivery.
The physical OLED/RF run and a repeat using a live onboard fix are pending.
