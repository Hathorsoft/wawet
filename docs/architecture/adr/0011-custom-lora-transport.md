# 0011 — Dull custom LoRa transport (MVP replacement for Reticulum)

Status: Accepted; board-level (MicroPython/SX1262) bearer pending A04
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
connection setup — carrying opaque bytes. Authenticity, replay and flood
protection stay in the v1/v2 envelope; the transport enforces only a payload
bound. The radio is injected as a `RadioLink`, so the same transport drives a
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
broadcast has no relays, and replay protection already lives in the envelope.

## Consequences

Adds `packages/wawet/lora_transport.py` and `tests/test_lora_transport.py`
(9 tests: three-node broadcast excluding the sender, byte-identical v1 frame
round-trip, conservative delivery, idempotent close, oversize/close guards,
receiver-error containment, stats, and a no-Reticulum import guard). The repo
gate is green (126 tests). `rns_adapter.py` remains for the pinned spike and any
optional RNS integration; ADR 0002 stays Experimental as a reference. The custom
transport is the MVP-direction path. The board-level bearer (MicroPython +
SX1262 implementing `RadioLink`) and on-air measurement remain ahead — that is
hardware work, not software parity.

## Revisit gate

If the MVP grows past three-node direct broadcast (relays, larger fleets,
store-and-forward), revisit whether the dull broadcast transport suffices or a
lightweight link layer is needed. A04 board integration will exercise
`RadioLink` against a real SX1262 and measure discovery/delivery/airtime.