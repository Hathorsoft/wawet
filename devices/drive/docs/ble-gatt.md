# Proposed BLE GATT design

Status: Proposed; GATT mechanics bench-proven board-to-board (19 Dec 2026) and phone-as-central (20 Dec 2026, see below), but no production firmware or mobile implementation yet. This is an application
control channel, not a replacement radio network. Baseline reporting cannot
require a continuously paired phone. Do not reserve production UUIDs before
reviewing interoperability and pairing UX.

For prototype interoperability use service
`5e7c1000-6c7d-4c98-a278-1a7f2d34a001`; characteristic UUIDs replace `1000`
with `1001`…`1006`. These are project-chosen prototype UUIDs, not Bluetooth SIG
assigned numbers or a certified profile.

| Suffix | Characteristic | Properties / access | Purpose |
| --- | --- | --- | --- |
| 1001 | Capabilities | Read; public non-identifying data | BLE protocol version, device role, supported envelope versions, max message size |
| 1002 | Command | Write with response; encrypted authenticated pairing | Stationary configuration, consent, fresh phone fix, optional report request |
| 1003 | Result | Indicate; paired | Correlated command acknowledgement/error, never assume a radio recipient received it |
| 1004 | Nonce | Read; public (freshness binding, not a secret) | The open pairing window's fresh nonce, read by the phone to bind its pair frame (ADR 0014) |
| 1005 | Diagnostics | Read/notify; paired explicit opt-in | Aggregate counts and fault state; no stable identity/location by default |
| 1006 | Events | Notify; paired opt-in | Bounded received/report stream to phone; no raw movement broadcast |

Capabilities is the fixed 8-byte structure: uint8 BLE version (=1), uint8 role
(1 Drive), uint16 event-version bitset (bit0 v1), uint16 maximum logical message
(512), uint16 feature bitset (initially 0), all big endian. Unknown bits ignored.

## Proposed framing

Every fragment begins with 8 bytes: uint8 framing version (=1), uint8 operation,
uint16 request ID, uint16 total body length, uint16 body offset, big endian.
Fragment data must fit negotiated ATT MTU minus ATT overhead and this header.
For default MTU 23 that leaves 12 body bytes. Capabilities uses its fixed format,
not this header. Reassembly accepts one request per connection, total ≤512 bytes,
contiguous offsets only, no overlap, and a five-second timeout. Reject gaps,
wrong versions, changing lengths or replayed completed request IDs. Disconnect
clears pending state. Body syntax is documented per operation, not arbitrary JSON.

Prototype operations: 0x01 read configuration, 0x02 pairing request (see
pairing section), 0x03 supply fresh location/time, 0x04 submit event envelope,
0x05 diagnostics consent, 0x06 request firmware-update handoff, 0x07 request
stationary configuration change, 0x80 result.
Only 0x04 has a body specified now (the exact 38-byte v1 envelope). Other command
bodies and the result format remain reserved pending the firmware prototype;
unsupported commands must be rejected, not guessed. The open wire-contract
decisions (re-pair proof transport, the authenticated-connect protocol, the op
0x03 body and the result format) are laid out as options with recommendations in
`ble-wire-contracts-options.md` (22 December 2026), awaiting maintainer decision.
This is therefore a draft GATT design, not a complete production control protocol.

Pairing/control questions: a no-display product needs tested authenticated
out-of-band provisioning or another suitable mechanism. Do not label “Just Works”
MITM-resistant. Require deliberate physical confirmation while stationary for
ownership/reset operations. Keep secret provisioning material out of public
capabilities/diagnostics. Firmware transfer needs a separate signed, resumable,
recoverable design; a BLE write response does not authorise arbitrary flashing.

Negative tests required for implementation: MTU 23, long frames, interleaved IDs,
replay, pairing downgrade, partial transfer/disconnect, expired phone fix,
permission denial, update power loss and ownership reset. Phone background
limitations and reliable stationary-state detection remain open.

## Feasibility on the bench boards (assessed 19 December 2026)

**FACT (MicroPython bluetooth docs; Hubble/WaveShare ESP32 guides):** the
ESP32-S3 on these Heltec V4 boards supports BLE, and the board's MicroPython
v1.29 is well above the v1.22 line where `aioble` support is cleanest. The
recommended path is `aioble` (high-level, asyncio-based) running the Drive as a
**GATT peripheral** while the phone is the central; MicroPython's lower-level
`bluetooth` module exists but `aioble` is the documented recommendation. The
ESP32-S2 is WiFi-only (no BLE) - not our part.

**DESIGN CONSTRAINT (MicroPython bluetooth docs):** on ESP32, BLE "will not
operate correctly and will probably lock up the board" if the system clock is
below 80 MHz; keep the clock at or above 80 MHz when enabling BLE.

**DEPENDENCY NOTE:** `aioble` (and its asyncio deps) installs on the board via
`mip` - a device-side MicroPython library, the same category as the board's
existing `lib/lora/` driver, not a host package, so the repo's
`dependencies = []` invariant is unaffected. Its flash/RAM footprint on the
board should still be measured before committing to it.

**PAIRING IS NOW IMPLEMENTED AS AN AUTHENTICATED EXCHANGE (ADR 0013/0014, 20 Dec 2026):**
the previously deferred BLE pairing flow is now implemented. A button-gated window
issues a fresh nonce (read from characteristic 1004); the phone's pair frame
(op `0x02`, 56-byte body = 16-byte key_id + 32-byte secret + 8-byte nonce) is bound
to that nonce so a captured credential cannot replay; re-provisioning an existing
`key_id` requires a proof of the old secret (HMAC); and claiming the active session
requires an authenticated single-use challenge. Rejection statuses on Result: `0x01`
no window, `0x02` list full, `0x03` bad frame, `0x04` pair rejected (stale nonce /
missing proof / tombstoned / low entropy), and `0x05` not encrypted (the pair frame
arrived over a cleartext link; the R2-01 encryption gate refuses it). The pair
frame exchange is bench-proven (a positive bench plus a negative bench including
stale-nonce rejection), and authenticated numeric comparison is proven
end-to-end with a real phone as central (matching number on both sides, enc=1
auth=1 - ADR 0014, R3-03). BLE LE Secure Connections encryption is now enabled
and gates pairing (the Drive refuses a cleartext pair frame with `0x05`,
bench-proven both ways). Per-pairing owner confirmation (R3-04) is implemented:
the LE-SC session number shows on the onboard SSD1306 OLED and the PRG button
(GPIO0) gates `gap_passkey` plus a single-use owner-confirmation flag (commit
`6530df5`); the dropped-link `gap_passkey` call is now guarded against
`OSError` (commit `dc1380d`). Owner confirmation is bench-verified at the radio
level (21 December 2026): the PRG-button press gated `gap_passkey`, the OLED
and the phone showed the same numeric-comparison number, and the link reached
`enc=1 auth=1` / `BOND_BONDED` (that verification run paired through Android
settings; the app-layer pair-command frame under owner confirmation stays
covered by the host tests and the R3-03 full-flow run). The window-open button
remains simulated (`open_window()`); bonded-key persistence now has a
host-tested seam (`wawet_store.py`: snapshot/restore of pairing state and secrets),
with board `FileStore` wiring deferred to the production BLE app. The LoRa command path keeps its
pre-provisioned MVP bench keys; this is the BLE control-channel ownership flow (D07).

**EMPIRICAL FINDING (corrected, 19 December 2026, Wawet-7288, BLE advertising
authorised by the maintainer):** the flashed MicroPython build **does** provide
a functional BLE controller. An earlier smoke test wrongly reported ENODEV
because it never called `ble.active(True)` to power the radio first - the
MicroPython `bluetooth` API requires explicit activation before any other
method, and an un-activated radio returns ENODEV. The corrected test on
Wawet-7288: `ble.active(True)` -> True; `ble.config('mac')` printed a MAC
(stack up); `ble.gap_advertise(...)` started advertising;
`ble.gap_advertise(None)` stopped it cleanly. **BLE is available on the current
firmware; no firmware reflash is needed.** `aioble` is still not installed - it
can be added via `mip`, or the built-in low-level `bluetooth` API can be used
dependency-free.

**VERDICT:** the BLE control channel is **unblocked** on the current firmware,
and its GATT mechanics are now **bench-proven** (card 16 items 2-4). A
board-to-board stub proof on 19 December 2026 (peripheral Wawet-7288, central
Wawet-7cf0; BLE advertising authorised by the maintainer) ran the full loop:
advertise -> scan -> connect -> service/characteristic discovery -> framed
command write (op 0x01, request id 1) -> framed result notify (op 0x80, request
id 1 echoed) -> PASS. The stubs are committed as
`devices/drive/firmware/test_ble_periph.py` and `test_ble_central.py`. This
proves the control-channel mechanics only; pairing/ownership and the production
protocol remain future D07 work.

**PHONE-AS-CENTRAL CONTROL PROOF (20 December 2026, Wawet-7288 + OnePlus 6):**
the control loop is now also proven with a real phone as the BLE central, not
just board-to-board. A minimal Gradle-free probe APK (BLE scanner + GATT client)
on a OnePlus 6 (Android 11) scanned, found `Wawet-Drive`
(D4:05:92:53:72:8A, RSSI -56), connected, discovered the control service +
Command/Result characteristics, enabled Result notifications (CCCD 0x2902),
wrote the framed read-config command `0101000100000000` (op 0x01, request id 1),
and received the correlated result `018000010001000000` (op 0x80, request id 1
echoed) via both notify and read - PASS; the Drive side corroborated with
PERIPH_GOT_CMD / PERIPH_SENT_RESULT. The probe is a bench tool kept outside this
repo until the maintainer decides to track it. Two Android gotchas were
root-caused and live in the `android-adb-bench` skill: scan results need a
runtime location grant a shell `pm grant` cannot satisfy on OxygenOS and are
silently suppressed while the phone is locked; and overlapping GATT writes (CCCD
+ command) are dropped, so operations must be serialized across callbacks.
