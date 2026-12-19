# 0011 — Dull custom LoRa transport (MVP replacement for Reticulum)

Status: Accepted; board-level bearer implemented and bench-validated 19 December 2026
Date: 19 December 2026

## Context

The MVP needs three Drive nodes to exchange authenticated event frames over a
shared LoRa channel. The existing path leans on Reticulum/RNS: the pinned spike
(`tools/rns_authenticated_spike.py`) and the A03 adapter (`wawet.rns_adapter`)
sit on an injected `PacketBackend` seam, with Reticulum as an optional runtime
dependency. RNS supplies addressing, routing, linking, announce and resource
services. The MVP uses none of them: three nodes, direct broadcast, and frames
already authenticated by the v1/v2 envelope. ADR 0002's Reticulum networking is
therefore deadweight for this scope, and the maintainer has directed that
software parity be reached with a fully custom solution rather than relying on
Reticulum.

## Decision

Add `wawet.lora_transport`: a dull custom transport that replaces Reticulum's
role for the MVP. It is a broadcast byte link — no addressing, no routing, no
connection setup — carrying opaque bytes. Authenticity and key pinning stay in the v1/v2 envelope;
replay/flood protection is a host-ingest concern (`wawet.security`) that the
transport and device bearer deliberately do not implement, and the transport
enforces only a payload bound. The radio is injected as a `RadioLink`, so the same transport drives a
real SX1262 on the Drive boards or the in-memory `SimulatedRadioLink` (wired by
`BroadcastNetwork`) used by the tests and desktop simulator.
`CustomLoraTransport` implements the frozen `EventTransport` boundary
(subscribe/send/close) with conservative `Delivery(medium="lora",
authenticated=False)` and low-cardinality integer stats. The package never
imports Reticulum; a test asserts that at the AST level.

## Alternatives

Continuing on Reticulum is rejected by the maintainer direction and because the
MVP exercises none of RNS's addressing/routing/linking — it is an external
dependency and deadweight at this scope. Reusing `RnsTransportAdapter` over a
custom backend was feasible (the seam is generic) but retains the RNS name and
framing; a dedicated dull module states the pivot more honestly. Adding
dedup/retry to the transport was rejected as premature: a three-node direct
broadcast has no relays, and replay protection lives in host ingest (`wawet.security`), not the transport.

## Consequences

Adds `packages/wawet/lora_transport.py` and `tests/test_lora_transport.py`
(9 tests: three-node broadcast excluding the sender, byte-identical v1 frame
round-trip, conservative delivery, idempotent close, oversize/close guards,
receiver-error containment, stats, and a no-Reticulum import guard). The repo
gate is green (126 tests). `rns_adapter.py` remains for the pinned spike and any
optional RNS integration; ADR 0002 stays Experimental as a reference. The custom
transport is the MVP-direction path.

The board-level bearer has since landed, completing the replacement on-device:
`devices/drive/firmware/wawet_lora.py` drives the SX1262 directly through the
on-board micropython-lib `lora-sx126x` driver — no muReticulum, no RNS — as a
dull broadcast byte link (`send`/`poll`) on the authorised bench profile
(868.3 MHz, SF8/BW125, CR4-5, 5 dBm conducted cap), with listen-before-talk
gating every transmit and bounded random backoff. `test_lora_bearer.py` is its
on-device harness. Validated 19 December 2026 on all three Heltec boards: a
three-node authenticated exchange delivered and verified 6/6 v2 frames with
zero verify failures. A same-day adversarial review then fixed two bearer
defects — a CRC-drop check that tested an attribute the driver never sets (so
the first run's `crc_err=0` was a dead counter, not evidence) and an unenforced
TX-power cap — and a post-fix hardware re-run kept delivery at 6/6 while the
functional CRC counter dropped one corrupt packet on each of two boards.
A04's broader device integration (GNSS,
tactile UI, power, BLE) and field discovery/latency/airtime measurement remain
ahead.

## Revisit gate

If the MVP grows past three-node direct broadcast (relays, larger fleets,
store-and-forward), revisit whether the dull broadcast transport suffices or a
lightweight link layer is needed. The bench exchange has exercised the bearer
against a real SX1262 and confirmed delivery; field measurement of
discovery/latency/airtime remains with A04/A05 and the deferred measurement
cards.