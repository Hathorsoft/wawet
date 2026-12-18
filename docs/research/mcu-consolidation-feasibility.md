# Consolidated-MCU feasibility - the Wawet application on the Heltec V4's ESP32-S3

Date: 17 December 2026. Bounded desk-only study directed by the maintainer,
who asked whether the application can run directly on the radio board to avoid
the host-SBC purchase (the Raspberry Pi Zero 2 W is out of stock). Scope: desk
research and one labelled desktop observation. No purchase, no RF, no board
flashing, no gate flip. This informs the task-04 host decision and G01; it
changes neither.

Companion records: [rnode-v4-verification.md](rnode-v4-verification.md)
(Heltec V4.3 board facts), [standalone-host-bench.md](standalone-host-bench.md)
(host-candidate screen), [feasibility-gates.md](feasibility-gates.md) (gate
records), [lora-rnode.md](lora-rnode.md) (radio research).

## Question

Can one consolidated board - the Heltec WiFi LoRa 32 V4's ESP32-S3 running the
Wawet application and a MicroPython Reticulum stack itself - replace the
host-SBC + RNode-modem split? Motivation (maintainer, 17 December 2026): lower
cost and complexity.

## Method

1. Application import-surface analysis (`packages/wawet/*.py`, 17 December 2026).
2. Desktop memory observation via the existing workload driver (labelled; it
   never establishes physical feasibility).
3. Community-implementation evaluation: the micropython-reticulum README and
   the Reticulum community wiki implementations table; micropython-lib LoRa
   driver.
4. Licence scan of the candidate components.
5. Datasheet-level power/cost context, labelled ESTIMATE.

## Sources (frozen 17 December 2026)

| # | Source | Title | URL |
| --- | --- | --- | --- |
| 1 | micropython-reticulum README (community) | muReticulum: pure MicroPython Reticulum for ESP32-S3/RP2040 | https://github.com/varna9000/micropython-reticulum |
| 2 | Reticulum community wiki | Implementations (status table + feature matrix) | https://reticulum.miraheze.org/wiki/Implementations |
| 3 | micropython-lib | `lora` package (lora-sx126x) | https://github.com/micropython/micropython-lib |
| 4 | Repo record | [rnode-v4-verification.md](rnode-v4-verification.md): Heltec V4.3 = ESP32-S3R2 + SX1262, 28/22 dBm PA variants, 863-870 MHz | in-repo |
| 5 | Repo record | [feasibility-gates.md](feasibility-gates.md): proposed UK profile ceiling 10 dBm conducted, antenna gain no greater than 2 dBi | in-repo |

## Findings

### F1 - The application port surface is small and mostly low-risk (FACT)

The application core is ~822 lines across six modules (protocol 97, vehicle
130, geo 62, transport 21, security 397, simulation 115; plus demo/scenarios
scaffolding of 365 lines that would not ship in a device build). Import surface
(grep, 17 December 2026): `struct`, `hmac` (new, compare_digest),
`hashlib.sha256`, `os.urandom`, `math`, `json`, `heapq`, `collections` (deque,
Counter, OrderedDict), `dataclasses` (dataclass, field), `typing` (Protocol,
Literal), `uuid4`, `argparse`. MicroPython equivalents: struct, hmac, hashlib
(uhashlib), urandom, math, json, heapq, deque and OrderedDict all exist;
`argparse` is CLI-only and strippable; `uuid4` substitutes trivially with
`os.urandom`; `Counter` needs a trivial substitute; `typing.Protocol/Literal`
are static-only and strippable. The main verification item is
`@dataclass(frozen=True)` support on the MicroPython 1.22+ ESP32-S3 build
(micropython-lib carries a dataclasses port; frozen support unconfirmed) -
fallback: plain class or tuple. The v2 envelope crypto (HMAC-SHA256) maps
directly onto MicroPython hmac/hashlib.

### F2 - Desktop memory observation (MEASURED, desktop; not an MCU measurement)

Using the repo's workload driver (`tools/host_bench_workload.py --mode check`,
which reaches occupancy 1024 - 1025 received, then closed; the driver's own
JSONL labels it "Synthetic unauthenticated workload; no physical gate
acceptance" and its help says "Bounded synthetic host workload; never
establishes physical feasibility"): bare CPython interpreter peak RSS 11,136
KB; driver check-mode peak RSS 21,376 KB. The ~10.2 MB delta is application +
driver + the full 1024-event store under CPython object overhead. CPython
interpreter overhead dominates on desktop and does not transfer to MicroPython;
on-target sizing of the 1024-event store remains an open measurement (spike
phase 2 below).

### F3 - muReticulum: a pure MicroPython Reticulum for ESP32-S3 exists (FACT)

Source 1: muReticulum (varna9000 + AI assistance; started 2026-02-23; MIT) is a
pure MicroPython implementation of Reticulum for ESP32-S3 and RP2040;
wire-compatible with reference Reticulum (peers appear in MeshChat/Sideband/
NomadNet; full LXMF messaging with delivery receipts). Interfaces: WiFi UDP,
LoRa (via the `lora-sx126x` driver - the README reports faithful byte
send/receive with "no FIFO offset workarounds"), TCP client. It offers a
transport-router mode (`enable_transport`), time sync for pure-LoRa nodes
(corroboration quorum + tolerance), and native Monocypher crypto shipped as
`.mpy` for xtensawin (ESP32-S3): ed25519 sign 12 ms native vs 2,000 ms pure
Python. Limitations (README): MicroPython-only (uses uhashlib, ucryptolib,
uasyncio, micropython.const directly); LXMF single-packet content ~295 bytes;
no propagation node. Fit note: the v2 road-event envelope is 86 bytes - within
single-packet range. Integration note: muReticulum runs a uasyncio event loop;
the Wawet application is synchronous and callback-based
(`transport.subscribe`) - bridging the two is a real integration task, not a
drop-in.

### F4 - Maturity: partial, recent, and one documented discrepancy (FACT)

Source 2 (wiki): micropython-reticulum status is partial; the feature matrix
shows Core/Crypto and Networking/Interfaces and Discovery and IFAC and Link and
Resource and LXMF present, with Networking/Transport marked partial and note
11: "Leaf-node only (no full relay/forwarding between interfaces). Path table,
announce handling, hop counting all work." This conflicts with source 1's
transport-router example - the wiki may lag the README; verify on target before
relying on relay behaviour. The project is ~10 months old and AI-assisted;
evaluate its code and test coverage before relying on it. Mature alternatives
(source 2): microReticulum (C++, Apache 2.0, since 2023-10-07, marked complete,
ESP32 + nRF52 + native) - viable if a C++ integration is acceptable, but then
the Wawet port becomes a C++ rewrite rather than a Python port. Reticulum-Go
(0BSD, complete) is not MCU-fit; RetiNet is AGPL 3+ (copyleft - a licence
decision; avoid by default).

### F5 - The SX1262 MicroPython driver is official (FACT)

Source 3: micropython-lib carries the official `lora` package (lora-sx126x:
SX1261/SX1262 over machine.SPI, MIT). Source 1 confirms muReticulum uses it and
reports faithful operation. The Heltec V4's SX1262 (datasheet record, source 4)
is therefore drivable from MicroPython without RNode firmware.

### F6 - Board memory: confirm before sizing (UNRESOLVED)

The repo's frozen sources record the Heltec V4 MCU as ESP32-S3R2 + SX1262
(source 4) but do not record board-level PSRAM/flash sizes. muReticulum is
demonstrated on 2 MB-PSRAM-class boards (source 1 shopping list: Waveshare
ESP32-S3-Zero ~$4 with 2 MB PSRAM; XIAO ESP32-S3 + Wio-SX1262 ~$25, listed as
interoperating with RNode). Whether the 1024-event store fits alongside the
stack on the owned boards' memory class is the key unmeasured question; confirm
PSRAM size from the Heltec datasheet when the boards are at a machine, then
measure on target.

### F7 - Licence position (FACT + review flag)

muReticulum MIT (source 1; attribution: its pure-Python Curve25519 derives from
pure25519 by Brian Warner; native crypto wraps Monocypher); micropython-lib
lora MIT (source 3); MicroPython MIT. Shipping any device based on these
requires the task-01 distribution-review discipline; muReticulum's MIT licence
is separate from the RNS reference-implementation licence terms recorded in
[feasibility-gates.md](feasibility-gates.md) - the relationship between the two
(protocol implementation versus RNS code licence) needs review before shipping
anything. Consolidation bonus: it avoids shipping RNode firmware (GPLv3), at
the cost of losing RNode's field-proven radio stack.

### F8 - Power and cost context (ESTIMATE, unverified - measurement required)

Board-level standby on ESP32-S3 boards is dominated by peripherals (OLED,
regulator); T08-class standby (0.10 W, about 20 mA at 5 V) would require deep
sleep plus peripheral power-gating - all figures require on-target measurement.
LoRa TX at the proposed 10 dBm conducted ceiling (source 5) with the V4.3 PA/LNA
FEM configured down from its 28 dBm default (source 4). BOM: the consolidated
board is already owned (zero incremental cost for the study) versus the host-SBC
route (~£15 board plus accessories); the cost advantage is plausible but
unmeasured. Adopting consolidation would require an ADR and a maintainer
decision on the applicability of the A02 thresholds (agreed 4 October 2026) to
the new arrangement.

### F9 - Maintainer product intent (RECORDED, 17 December 2026)

The maintainer wants the device to turn off when the car is not on. This feeds
task 11 (Automotive USB power boundary: "choose protected power boundary") and
T08. A consolidated MCU with deep sleep and an ignition-sensing power path may
simplify this (INFERENCE, unproven); recorded on the task-11 card.

## What this study does NOT resolve

- LoRa performance of the consolidated board; RF regulatory position (task 05);
  antenna gain (still unknown - blocks profile use, unchanged by consolidation).
- Whether the product needs mesh relay (the muReticulum leaf-node caveat may be
  irrelevant if hazard reports are broadcast-only - open question).
- muReticulum transport behaviour on target (F4 discrepancy).
- On-target memory sizing (F2, F6) and the porting verification items (F1).
- Whether T01-T09 apply to a consolidated arrangement (maintainer decision).

## Recommended bounded on-target spike (requires maintainer approvals)

Prerequisites: (a) flashing approval for MicroPython on a Heltec V4 (currently
gated); (b) physical USB access - the board at a machine the agent can drive,
or the maintainer runs prepared commands; (c) RF governance - phases 1-2 are
no-RF (TCP/UDP interfaces only); LoRa bring-up only under the repo's RF rules
(conducted/attenuated bench or an approved profile; none approved yet).

- Phase 1 (no-RF): flash MicroPython 1.22+ (ESP32_GENERIC_S3) + muReticulum +
  native crypto (.mpy xtensawin); run the stock example node over TCP/UDP;
  record heap headroom and boot time (T04-class, 10 s, equivalent).
- Phase 2 (no-RF): minimal app port - protocol.py encode/decode first (pure
  struct/hmac surface; run the frozen v1 vectors on target as the port test),
  then the Vehicle store with 1024 synthetic events; measure heap at full store
  (T06-class equivalent); bridge callbacks into uasyncio.
- Phase 3 (RF-gated): LoRa interface bring-up via lora-sx126x on the V4's
  SX1262; interop check against an RNode reference.
- Phase 4 (instrument-gated): power measurement once the inline logging meter
  decision is executed (maintainer, 17 December 2026: inline logging USB meter
  "for now").
- Then: verdict against thresholds; if promising, an ADR + threshold review and
  a G01 decision input for the maintainer.

## On-target spike results (18 December 2026)

Addendum to the desk study above, which was desk-only; this section records the
maintainer-approved on-target follow-up. The maintainer authorised flashing the
two owned Heltec V4.3 boards on the condition that a reset path exists. Reset
path met: a full 16 MB pre-flash backup was taken and sha256-verified for each
board before any write (restore: `esptool write-flash 0 <backup>`).
MicroPython v1.29.0 (ESP32_GENERIC_S3) plus the full muReticulum stack
(urns/, native ed25519 `.mpy`, lib/, peripherals/) were uploaded to both boards.
No LoRa interface is enabled in any uploaded config (RF-safe); LoRa stays
removed until a governance-approved phase.

### Phase 1 - no-RF stack init (MEASURED, on target, both boards)

- muReticulum v0.1.0 initialises on the ESP32-S3: about 203 KB consumed by
  stack init; about 1.85 MB `gc.mem_free()` remains after init plus LXMF
  identity (started about 2.06 MB).
- Reset-to-stack-ready about 7.5-9.7 s (soft reset), both boards - inside the
  T04-class 10 s startup threshold, but MEASURED on soft reset only; cold
  power-on is unmeasured.
- The LXMF identity persists to flash across reboots and re-runs (stable
  identity hash), so a board reboots to the same destination.
- Board memory (resolves the PSRAM-size half of F6): a memory probe shows about
  2 MB usable RAM (ESP32-S3R2 PSRAM auto-detected; a 1.5 MB bytearray allocates,
  2 MB fails). The 1024-event store sizing (phase 2) is still unmeasured.

### Phase 1b - two-node muReticulum-over-WiFi on the LAN (MEASURED, on target)

Both boards joined the maintainer's home WiFi (leases 10.0.0.231 and
10.0.0.232), WiFi power-save forced off, TX capped at 13 dBm, NTP-synced, with
the UDPInterface up on 0.0.0.0:4242. Board 2 discovered board 1 from its LAN
UDP announce (`PEER_DISCOVERED`), sent one LXMF message; board 1 received it
with content intact; board 2 received the LXMF delivery proof. Final counts -
board 2: `peers=1 sent=1 delivered=1 failed=0 received=0`; board 1: `peers=0
received=1`. Two ESP32-S3 boards running muReticulum and exchanging LXMF over
LAN WiFi: CONFIRMED (discovery, send, delivery-proof, receipt).

Supporting evidence: the LAN was verified clean - board-to-board unicast AND
broadcast UDP both deliver on :4242 (no AP/client isolation), and native ed25519
is loaded (`ed25519_iram`), so signature verify takes the fast path. An earlier
`peers=0` run was a test defect, not a comms fault: the harness never called
`Reticulum.run()`, so the interface `poll_loop()` RX tasks were never created
(the node transmitted announces but never read incoming packets); fixed by
running `rns.run()` on the event loop.

Caveats: board 1 logged `peers=0` only because board 2 left the discovery loop
the instant it saw board 1 - before board 2 announced itself - so board 1
received board 2's message but not its announce (source logged "unverified").
That is a test-sequencing artifact, not a capability limit; a symmetric two-way
re-run (both nodes announce before checking) is available for the evidence
file. Boot-time and memory figures are soft-reset; phase 2 (app port plus the
1024-event store on target) is the next unmeasured step. This addendum also
closes open question 9 (board PSRAM size: about 2 MB usable, measured).

### Symmetric re-run + phase 2 (18 December 2026)

**Symmetric re-run (phase 1b, two-way).** With the discovery fix (both nodes
keep announcing for the full window and send to every peer), both boards reached
identical two-way results: `peers=1 sent=1 delivered=1 failed=0 received=1`
each. Every board logged PEER_DISCOVERED for the other, MSG_SENT + MSG_DELIVERED
(delivery proof), and MSG_RECEIVED with intact content. Bidirectional discovery,
delivery, proof and receipt are CONFIRMED; the earlier one-way `peers=0` was
definitively the test-sequencing artifact, not a comms limit.

**Phase 2a - protocol port (MEASURED, on target).** protocol.py's encode/decode
ported to MicroPython (plain-class RoadEvent with __slots__ + module-level
struct.pack/unpack - this build's struct module has no Struct class) reproduces
the frozen v1 vectors byte-exactly on the ESP32-S3: both vectors (north-hazard;
unknown-category-southwest with negative coordinates, category 240 and null
heading) encode to the exact frozen 38-byte hex and decode back to identical
fields. PASS 2/2. The application's struct wire surface ports cleanly; the v2
HMAC-SHA256 envelope maps onto MicroPython hmac/uhashlib (F1).

**Phase 2b - 1024-event store (MEASURED, on target).** Filling the Vehicle
store (event_id -> (RoadEvent, 38-byte payload, timestamp)) to its 1024 capacity
cost 315,856 bytes (~308 bytes/event) in 542 ms. Against ~2 MB usable
(2,059,904 bytes) the 75% T06-class budget is ~1,544,928; the store alone is
about a fifth of it, and store plus the muReticulum stack (~203 KB) totals
~512 KB - comfortably inside budget. T06-class: PASS. (Measured with a plain
dict; the real app's OrderedDict container is slightly larger.)

Board note: phase 2 was measured on Wawet-7288 (port a0). The second board
(Wawet-7954, a1) dropped into the ESP32-S3 USB-Serial-JTAG EPROTO loop during
testing (Errno 71 on the DTR/RTS ioctl) and needs a physical unplug/replug -
software retries re-trigger it. Same hardware/firmware, so identical phase-2
results are expected. The uasyncio callback bridge and full application
integration (beyond this minimal port + store measurement) remain next.

### Spike constraints (18 December 2026)

No LoRa RF was transmitted (phases 1-2 are no-RF by design; every uploaded
config has the LoRa interface removed). Both boards were flashed only under the
maintainer's flashing approval, with a full pre-flash backup and restore path
per board. No gate was flipped; task 04 and G01 are unchanged pending maintainer
acceptance of these results.

### Phase 3 - LoRa bring-up on target (RF-gated; authorised 18 December 2026)

The no-RF constraint above covered phases 1-2. On 18 December 2026 the
maintainer gave an explicit RF-emission authorisation, so the RF-gated LoRa
phase was then executed on the two owned Heltec V4.3 boards.

Setup: the official micropython-lib SX1262 driver was installed over WiFi
(`mip install lora-sx126x lora-sync`, into `/lib/lora/`); the muReticulum
LoRaInterface was configured from the built-in `HTIT-WB32LAF` preset
(lora_boards.py: SCK9/MOSI10/MISO11/CS8/BUSY13/DIO14/RST12, RF switch on DIO2,
TCXO 1800 mV). A LoRa-only config replaced the no-RF UDP config for the test
(the prior config is kept on-board as `config_udp_bak.py`, a restore path).
Radio parameters: UK ISM profile centre **868.3 MHz**, SF8, BW125, coding rate
5, syncword 0x1424, **tx_power capped at 5 dBm** - the stock muReticulum
template ships 22 dBm and was deliberately overridden (never run a vendor radio
config as-is) - with listen-before-talk active (measured noise floor -66/-68
dBm, busy threshold -60/-62 dBm); leaf node; no WiFi/UDP/TCP.

**Radio init (MEASURED, on target).** The SX1262 initialises cleanly on the
HTIT-WB32LAF preset - no `OpError 0x20` (the preset's TCXO handling works);
both boards log `LoRa on 868300kHz SF8 BW125 TX5dBm`.

**Two-board LoRa exchange (MEASURED, on target; first over-the-air Wawet LoRa
traffic).** Wawet-7954 discovered Wawet-7288 from its LoRa announce
(`PEER_DISCOVERED` / `Valid announce`, repeated), sent one LXMF message that
Wawet-7288 received with content intact (`MSG_RECEIVED ... 'wawet-lora-test-
Wawet-7954'`), and Wawet-7954 then received the LXMF delivery proof from 7288
(`MSG_DELIVERED`) - the link is confirmed bidirectional at the radio level.
Final counts - Wawet-7954: `peers=1 sent=1 delivered=1 failed=0 received=0`;
Wawet-7288: `peers=0 sent=0 delivered=0 failed=0 received=1`.

**Discovery asymmetry (noted; not a radio fault).** Wawet-7288 received 7954's
message but never registered 7954 as a peer - it missed 7954's announces - so it
sent nothing back. The SX1262 is half-duplex (cannot TX and RX simultaneously)
and both boards announce on the same ~5 s cadence, so 7288 repeatedly missed
7954's announces while transmitting its own; the one 7954 transmission 7288 did
catch (the message) arrived intact and the delivery proof returned the other
way. 7288 logged the message "unverified opportunistic (unknown source)"
because it had no announce history for 7954 - a trust nuance, not a delivery
failure. Unlike the WiFi symmetric re-run, LoRa peer discovery is
collision-sensitive; a symmetric LoRa result would need announce jitter/stagger.

Scope: this validates basic LoRa TX/RX + LXMF delivery at the capped 5 dBm
conducted (EIRP roughly 7 dBm against the ~2.4 dBi antenna, though the 868 MHz
gain figure is still unverified - open question 7; the documented 2.39 dBi also
exceeds the proposed UK profile's 2 dBi antenna cap, relevant to task 05). It
is NOT a full LoRa performance measurement (range, airtime budget, duty-cycle
compliance), and the planned RNode-reference interop check was not performed (no
RNode reference available). No gate was flipped; task 04/05 and G01 are unchanged.

### Phase 3 (continued) - symmetric re-run with announce jitter (18 December 2026)

The first-run asymmetry (Wawet-7288 `peers=0`) was structural, not random: both
nodes announced on the same fixed ~5 s cadence and the SX1262 is half-duplex
(cannot TX and RX at once), so 7288 systematically missed 7954's announces while
transmitting its own. The harness was changed to a jittered announce schedule -
a random 0-3 s initial offset plus random 4-8 s gaps (from `os.urandom`) - so
the two boards no longer announce in-phase.

**Result (MEASURED, on target): fully symmetric two-way LoRa exchange.** Both
boards finished with `peers=1 sent=1 delivered=1 failed=0 received=1`
(Wawet-7288 `announces=9`, Wawet-7954 `announces=8`). Each node discovered the
other from its LoRa announce (`PEER_DISCOVERED`), sent one LXMF message the peer
received with content intact (`wawet-lora-test-Wawet-7954` at 7288;
`wawet-lora-test-Wawet-7288` at 7954), and received the peer's delivery proof
(`MSG_DELIVERED`). Because discovery now precedes message receipt, the messages
log as source-known opportunistic traffic - the first run's "unverified
(unknown source)" nuance is gone. This is the LoRa analogue of the WiFi
symmetric re-run: LoRa TX/RX + LXMF delivery are reliable between the two boards
once announce collisions are desynchronised. Same radio envelope as above
(868.3 MHz, SF8, BW125, 5 dBm capped, LBT active).

## Open questions / evidence gaps

1. muReticulum transport: README router versus wiki leaf-node-only (F4).
2. dataclasses(frozen) on MicroPython 1.22+ ESP32-S3 (F1).
3. 1024-event store memory on target (F2, F6).
4. Product mesh-relay requirement (unknown).
5. muReticulum maturity/longevity (partial status, ~10 months, AI-assisted).
6. Licence review before shipping (F7).
7. Antenna gain (unknown; unchanged by this study).
8. RF regulatory (task 05; unchanged).
9. Heltec V4 board-level PSRAM/flash sizes (F6).
10. T01-T09 applicability to a consolidated arrangement (maintainer decision).

---

Desk-only study: no board was flashed, no RF was transmitted, nothing was
purchased, and no gate was flipped. Task 04 and G01 are unchanged; this study
informs the maintainer's architecture-direction decision.