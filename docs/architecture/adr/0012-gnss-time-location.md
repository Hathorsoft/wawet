# 0012 — Onboard GNSS for Drive time and location

Status: Accepted (direction); L76K modules fitted to the bench boards
21 December 2026, hardware validation under way
Date: 19 December 2026 (updated 21 December 2026)

## Context and evidence

Card 06 ("GNSS versus phone location") and open-questions priority 3 asked
whether the recommended Drive needs onboard GNSS. ADR 0007 accepted the
principle of comparing onboard GNSS with phone/hybrid through measurements but
left hardware selection Proposed. The Drive app core (A04) now runs behind
agnostic seams: an injected clock callable and a `LocationProvider` with a
`NoLocation` default — reports are withheld without a fresh fix (D03) and
bench demos use fixed test positions. The standalone goal (D02) requires an
independent source of position and time on the unit.

**FACT (Sources 2–5 of the candidate study, accessed 19 December 2026):** the
Heltec WiFi LoRa 32 V4 family added an SH1.25-8-pin GNSS interface, and Heltec
sells a vendor-matched L76K GNSS module accessory listed at USD 8.00 with an
8-pin adapter cable, stated "fully compatible with WiFi LoRa 32 V4". The V4
datasheet assigns GNSS-dedicated functions: GPIO38 GPS_RX, GPIO39 GPS_TX,
GPIO40 GNSS_Wakeup, GPIO41 GNSS_PPS, GPIO42 GNSS_RST. Board-side integration
for the bench fleet is therefore low-effort.

**ASSUMPTION (updated 21 December 2026):** the bench boards are confirmed as
Heltec WiFi LoRa 32 V4.3 and the maintainer fitted L76K modules to the
dedicated SH1.25-8 GNSS ports on two of them; the exact PCB revision remains
unrecorded — record markings and revision at bring-up.

## Decision and scope

The maintainer chose onboard GNSS as the Drive unit's time and location source
on 19 December 2026: a GNSS module supplies both position and time, fitting
the standalone goal, at the cost of a purchase deferred under the no-spend
rule. This ADR records the direction only. Firmware keeps its hardware-agnostic
seams; no GNSS-specific code lands until hardware exists. A bounded desk study
(`docs/research/gnss-module-candidates.md`) shortlists candidate module classes
and records procurement and integration constraints. Module selection,
measurement and cost comparison remain open (card 06).

## Alternatives

Phone location over BLE is rejected as the primary source: it makes the unit
phone-dependent contrary to the standalone goal, and permissions, BLE disconnect
and locked/background behaviour can prevent reports (hardware-concepts GNSS
tradeoff). It remains a candidate improvement path (hybrid) per ADR 0007.
Deferring with a bench test clock only was rejected: it leaves no product path
to time validity. An RTC-only source was rejected: time without position, and
the feature matrix already treats a separate RTC chip as investigate-only.

## Consequences and limitations

The BOM gains a GNSS module and antenna against concept B's £16–£28 electronics
allowance (hardware-concepts; planning allowance, ±50%, no quotations obtained).
Antenna placement and sky view become design constraints, including heated
windscreens. Cold/warm-start behaviour, time validity and poor-sky-view
performance must be measured before release (card 06 evidence criteria; D03).
The purchase decision becomes a critical-path item gated by the no-spend rule.
GNSS reception is receive-only and adds no UK transmit regulatory burden
(`docs/research/uk-regulatory.md`). Vendor-stated module figures are not
measured Wawet results.

## Update — 21 December 2026

The Lobamop L76K four-pack arrived ahead of its ~22 December estimate. The
maintainer fitted modules to the dedicated SH1.25-8 GNSS ports of two bench
Heltec WiFi LoRa 32 V4.3 boards on 21 December 2026, so the pre-built receive
spike and parser (`wawet_gps.py`, `test_gps_spike.py`) are exercisable against
real hardware for the first time. The first on-board spike run captured **0
NMEA sentences** in a 45 s window at 9600 baud with VGNSS_Ctrl (GPIO34) driven
low, so reception is not yet proven; diagnostics are under way (carrier baud
38400/115200 per the shipping note, power/wake-up sequencing, connector
seating). Cold/warm TTFF and time-validity measurement (card 06) remain pending
until sentences are received.

## Revisit gate

If validation shows GNSS location/time is not reliable enough for D03 under
realistic conditions (poor sky view, heated windscreens, tunnels, parked power
removal), or if module+antenna cost breaks the concept B allowance, revisit:
phone-hybrid improvement returns as fallback per ADR 0007. Cards 06/10/11/12/13
remain open until hardware validation.