# Wawet — active todo (indoor development)

Consolidated plan for the next indoor-development push (MVP build phase).
Remaining work in dependency order. Updated 22 December 2026.

**Why "indoor":** a live GNSS *fix* needs sky view, so acquisition is a scheduled
bench step (board ready, disarmed/idle). Everything else — firmware, BLE pairing,
location logic, app core, UI — builds and bench-tests indoors. Per ADR 0012 (22 Dec)
the Drive uses **both** onboard GNSS and phone location, adopting the best available
fix, so phone location covers indoor development while GNSS covers vehicle use.

## Done (bench-verified) — the foundation being built on

- LoRa bearer `wawet_lora.py` — 6/6 authenticated frames across three Heltecs.
- Protocol/auth `wawet_proto.py` / `wawet_sec.py` — bit-exact vs the CPython reference.
- App-core scaffold `wawet_app.py` — ingest guards, D03 withholding, poll loop (12/12 on-device).
- GNSS/NMEA core `wawet_gps.py` — reception proven on hardware; GGA/RMC/ZDA + GSA/GSV/VTG diagnostics.
- BLE pairing `wawet_pairing.py` — authenticated numeric comparison (R3-03), owner confirm via OLED+button (R3-04), LE-SC encrypted link (R2-01).

## Next — dependency order

### Phase 1 · Foundations (unblock phone + location)

- [ ] **Finish BLE pairing / ownership (card 16)** — bench-only, no sky view:
  - NVS persistence of bonded keys — **done host-side** (`wawet_store.py` +
    `PairingManager`/`KeyRegistry` seams; 15 tests, gate 313). Board `FileStore`
    wiring deferred to the production BLE/pairing firmware.
  - Re-pair proof (R3-08): protocol design + fragmentation.
  - Authenticated connect (R3-09): wire protocol for the Drive-issued challenge.
  - Physical GPIO0 button → opens the pairing window (button already proven on GPIO0).
  - Remaining BLE control ops 0x03–0x07 (only 0x01/0x02 exist today).
- [x] **Location hybrid (card 06)** — best-of-both selection — **code done
  host-side** (`wawet_location.py`; 20 tests); card 06 stays open for physical
  fix/TTFF/accuracy evidence:
  - [x] `LocationProvider` adapter over `NmeaParser` (onboard GNSS) — built +
    host-tested against simulated NMEA; physical-fix validation deferred to the
    sky-view step.
  - [~] Phone-location ingest seam — `PhoneLocationProvider` exists (the op 0x03
    ingest point); the BLE op 0x03 wire body + paired-phone flow land with card 16.
  - [x] Selection logic — `LocationSelector` adopts the best available fix
    (preference order, freshness-aware); withholds per D03 when neither is fresh.

### Phase 2 · Integration (build the device)

- [ ] **Drive app-core expansion (A04)** — wire location + BLE + bearer into the
  board-side app: real location into signed reports, pairing/owner-confirm flow,
  phone-location ingest. Host-test + bench with injected sources.
- [ ] **Tactile UI + display (card 10)** — button taxonomy + OLED states (pairing,
  fix status, report sent). `wawet_display.py` (SSD1306) + GPIO0 button exist.

### Phase 3 · Validation

- [ ] **Bench validation harness (A05 prep)** — end-to-end indoor run: pair phone →
  Drive locates (sim GNSS or phone) → reports over LoRa → verified. Plus performance
  measurement (R2-01/R2-03).
- [ ] **GNSS physical validation (card 06 evidence)** — sky-view run (open window /
  out) for TTFF/fix/accuracy + close card 06. Scheduled bench step, not indoor.

## Recommended first step

Location hybrid + NVS persistence are code-complete host-side. The next Phase 1
work is **finishing BLE pairing (card 16)**: the R3-08 re-pair and R3-09
authenticated-connect **wire protocols** and the **op 0x03–0x07 wire bodies** are
wire-contract design decisions to settle (options drafted in
`devices/drive/docs/ble-wire-contracts-options.md`), then the GPIO0 button
wiring + board `FileStore`/op-0x03 wiring land with the production BLE app.

## Deferred (not indoor / post-MVP)

- Card 11 automotive USB power (partly bench); cards 12/13 antenna/thermal/vibration
  (need a vehicle); card 17 offline speech (optional, phone side).
- Network pilot (A09–A12), productisation (A13–A18), custom electronics (A06–A08),
  conditional expansion, deferred research — post-MVP or need external input.