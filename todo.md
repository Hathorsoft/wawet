# Wawet — active todo (indoor development)

Consolidated plan for the next indoor-development push (MVP build phase).
Remaining work in dependency order.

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

## Next milestone · Three-board standalone Drive demo (A04 → A05)

1. Exercise a phone-free hazard report using the existing Heltec OLED and PRG
   button. Use the host fixture first, then the stationary bench runner in
   the [firmware guide](devices/drive/firmware/README.md#three-board-drive-demo).
   One deliberate press on A sends one report. B shows it while approaching.
   C stays quiet outside the radius or on an opposite heading. B clears it
   at expiry. Missing or stale location suppresses sending.
2. Record the physical OLED transitions, per-board counters and limits in A05.
   The injected-position runner is implemented. The physical run is pending.
3. In parallel, obtain a real onboard fix and time, measure cold/warm
   acquisition and accuracy (card 06), and wire the live source into A04.
   Repeat A05 without a phone. G02 follows the prototype safety review.

Use card 10 for the stationary button and feedback study. Card 11 tracks the
automotive power boundary. Card 16 tracks optional phone pairing and fallback,
including re-pairing, reconnect, board persistence and the remaining control
operations. The first three-board run uses injected positions.

## Deferred work

Cards 12/13 cover antenna/mounting and environmental requirements. Card 17
covers optional offline speech. Custom electronics, the network pilot and
productisation follow prototype validation and their respective gates.
