# System architecture

Status: foundation decisions accepted; custom LoRa MVP transport implemented and
bench-validated (ADR 0011); radio/product architecture remains experimental.

```mermaid
flowchart TB
    App[Road reporting / future applications] --> Domain[RoadEvent + validation + relevance]
    Domain --> Boundary[EventTransport]
    Boundary --> Sim[SimulatedTransport]
    Boundary --> Custom[Custom LoRa transport ADR 0011]
    Custom -. dull broadcast .-> SXBear[Heltec SX1262 bearer]
    Boundary --> Adapter[Reticulum application adapter]
    Adapter -. backend seam .-> RNS[Reticulum networking]
    RNS --> Radio[RNode / LoRa interface]
    RNS --> IP[LAN / Internet IP interfaces]
    IP --> HaLow[Wi-Fi HaLow infrastructure bearer]
    Messaging[Future personal messaging] -. optional .-> LXMF[LXMF messaging and propagation]
    LXMF --> RNS
    Phone[Phone: maps / dictation / configuration] -. BLE .-> Drive[Drive application processor]
    Drive -. event interface .-> Domain
```

## Responsibilities

| Layer | Owns | Does not own |
| --- | --- | --- |
| Wawet | Event semantics, expiry, relevance, application abuse policy, UX | Radio routing protocol |
| Reticulum | Destinations, identity-based networking and heterogeneous interface transport | Whether a road report is true or relevant |
| LXMF | Optional messaging and propagation service | Automatic geographic road-report dissemination |
| RNode | Radio modem/interface firmware | Automatically running the Wawet application or full Reticulum host |
| Bearer | Physical/link connectivity | Application event taxonomy |

The role separation above is a design decision grounded in the
[Reticulum manual](https://reticulum.network/manual/understanding.html),
[hardware documentation](https://reticulum.network/manual/hardware.html) and
[LXMF upstream](https://github.com/markqvist/LXMF).

## Current executable path

A `Vehicle` accepts an `EventTransport` and a clock callable. `report()` creates
an event at the current position and sends encoded bytes. A delivery callback
validates bytes, applies temporal checks, retains bounded events and rejects
duplicates. `alerts()` prunes expiry and recomputes relevance against current
position. Unknown categories remain decodable but never become named alerts.

`EventTransport.subscribe(receiver)`, `send(bytes)` and `close()` form the
boundary. `Delivery` supplies receive time, medium and a conservative
`authenticated=False` default. Authentication metadata never means report
truth. The vehicle clock is authoritative for expiry; delivery timestamps are
informational. Adapters must marshal callbacks onto one application thread.

The Reticulum adapter (`wawet.rns_adapter`) implements this boundary over an
injected packet backend: callbacks are marshalled onto one dispatcher thread
through a bounded inbox, send failures are retained in a bounded retry queue and
re-sent byte-identically (preserving creation time and expiry), and close is
bounded and idempotent. Reticulum is not imported by the package
([ADR 0010](adr/0010-production-transport-adapter.md)).

The MVP bearer is now a custom dependency-free LoRa transport
(`wawet.lora_transport`, [ADR 0011](adr/0011-custom-lora-transport.md)): a dull
broadcast byte link that replaces Reticulum's role for the MVP and reuses the
authenticated v1/v2 envelope without adding a second crypto path. On-device,
`devices/drive/firmware/wawet_lora.py` drives the SX1262 directly through the
board's `lora-sx126x` driver (no muReticulum/RNS), with listen-before-talk
gating and a 5 dBm bench power cap. Bench-validated 19 December 2026: 6/6
authenticated frames delivered and verified across three Heltec boards, zero CRC
or verify failures. Reticulum remains an optional research path; the adapter is
retained for the pinned spike and any optional integration. On the device, the
Drive app core (`devices/drive/firmware/wawet_app.py`) sits on this bearer: a
board-side poll loop that verifies each frame over the v2 envelope, applies the
ingest guards and withholds reports without a fresh location fix (D03),
scaffolded and on-device-validated 19 December 2026.

The simulator schedules integer-second deliveries in deterministic order.
Named links model contact; a link must exist at send and delivery. It uses no
radio range model and no hidden retransmission, gossip or routing. Update a
vehicle's `Position` between clock advances to model motion. Applications can
be exercised through another transport without importing simulation code.

## Planned network path

The MVP now uses the custom dull broadcast LoRa transport (ADR 0011) instead of
a Reticulum stack; the gateway/RNS path below remains a deferred research option
for later expansion, not an MVP prerequisite.

Host a real RNS stack on a gateway first. Evaluate direct peer delivery and
identity-based routed delivery separately. Discovery overhead, peer contact
time and end-to-end frame size must be measured before choosing announcement
policy, geographic subscriptions or store-and-forward behaviour. Local
application dissemination must not become a second general routing protocol.
A re-send preserves original event creation time and expiry.

A tiny RNode-based edge is not yet an autonomous Wawet endpoint. Compare a
separate host processor, a constrained compatible implementation, and phone-
assisted operation. The recommended consumer concept needs useful standalone
operation; an always-present phone cannot silently become a requirement.

## Infrastructure and observability

Gateway hosts may expose logs and counters (valid, expired, duplicate, dropped,
rate-limited events), interface health and measured delivery latency. Later,
export low-cardinality metrics to Prometheus and provide opt-in MQTT/Home
Assistant bridges. Do not export raw locations or pseudonyms as metric labels.
Do not put Prometheus, map matching or speech recognition in tiny Drive firmware.
No executable Gateway service or firmware exists yet.
