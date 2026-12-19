# 0010 — Production transport adapter

Status: Accepted; superseded as the MVP bearer by ADR 0011 (custom LoRa
transport). The adapter is retained for the pinned RNS spike and any optional
integration.
Date: 18 December 2026

## Context

Task A03 (production transport adapter) is unblocked by G01 = GO. ADR 0003
already froze the boundary: `EventTransport.subscribe/send/close` with byte
payloads and conservative delivery metadata, application clocks own expiry, and
"callback adapters must serialise onto one application thread; no implied
authentication/truth". The pinned spike (`tools/rns_authenticated_spike.py`)
proved on real RNS 1.5.5 that a bounded, non-blocking inbox enqueue with
drop-and-count, signature gating and expiry-before-send works, and the contact
campaign delivered 6/6 across three Heltec nodes. The repository is
dependency-free: RNS is an optional spike-environment package, never a package
dependency, and `pyproject.toml` keeps `dependencies = []`.

## Decision

Add `wawet.rns_adapter`: an `EventTransport` implementation over a single
injected `PacketBackend` seam (`set_packet_handler` / `send` / `close`).
Reticulum is never imported in the package; the backend seam is the one
justified RNS integration point where the pinned spike wiring — and later the
Drive bearer — connects, so the adapter stays testable without the optional
dependency. Inbound frames are marshalled onto one dispatcher thread through a
bounded inbox (drop-and-count on overflow; the RNS thread never blocks and
never sees a receiver raise). Outbound failures retain the frame in a bounded
retry queue; `resend_pending` re-sends byte-identical frames, so a retry can
never re-stamp an event's creation time or expiry, and an injected `frame_expiry`
drops stale frames instead of spending airtime. Lifecycle: the dispatcher thread
starts lazily on first `subscribe`; `close` is idempotent, drains pending state,
stops the dispatcher within `shutdown_timeout` and closes the backend. All
bounds are finite and clock-injected, and `stats()` exposes low-cardinality
integer counters per the system observability rules. `Delivery.authenticated`
stays conservatively `False`.

## Alternatives

Direct RNS calls in domain code are rejected by ADR 0003 (they hinder testing
and invite a second routing protocol). A package-level RNS backend shim would be
untestable without the optional dependency and speculative until A04 hardware
integration, so wiring stays in the pinned spike. Unbounded or blocking queues
would stall the RNS callback thread; re-encoding on retry would re-stamp expiry,
violating the system requirement that a re-send preserves original creation time
and expiry. Geographic subscriptions and store-and-forward are excluded until
measured (system.md), so the adapter adds no routing behaviour.

## Consequences

Adds `packages/wawet/rns_adapter.py` and `tests/test_rns_adapter.py` (16 tests:
marshalling to one thread, inbox + retry bounds, byte-identical retry with
expiry preservation and stale-drop, signed frames carried unchanged across key
rotation/retirement, idempotent + bounded shutdown, outage recovery, and a
Vehicle end-to-end loopback). The planned adapter node in system.md is now
implemented at the seam; the Reticulum bearer itself is still planned — A04
integrates the selected host/radio on hardware and measures discovery, delivery
and airtime there. A03 closes software-complete; bearer wiring and on-air
measurement remain ahead of it. Key material lives at the backend (RNS
identity), not the adapter; the adapter's key-lifecycle test proves the
transport carries signed v2 frames byte-identically across registry
rotate/retire.

## Revisit gate

A04 hardware integration: wire the real bearer at the seam, measure
discovery/delivery/airtime on real hosts, and revise the seam or promote the
wiring into the package only on measured need (per ADR 0003's revisit gate).