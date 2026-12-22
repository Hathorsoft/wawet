# 0012 — Onboard GNSS for Drive time and location

Status: Accepted (direction); L76K modules fitted to the bench boards
21 December 2026; GNSS reception proven on hardware the same day (RX-pin
correction); fix/TTFF measurement pending the antenna + sky view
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

**FACT (Sources 2–5 of the candidate study, accessed 19 December 2026; pin
direction corrected against hardware 21 December 2026):** the Heltec WiFi
LoRa 32 V4 family added an SH1.25-8-pin GNSS interface, and Heltec sells a
vendor-matched L76K GNSS module accessory listed at USD 8.00 with an 8-pin
adapter cable, stated "fully compatible with WiFi LoRa 32 V4". The V4
datasheet assigns GNSS-dedicated functions: GPIO38 GPS_RX, GPIO39 GPS_TX,
GPIO40 GNSS_Wakeup, GPIO41 GNSS_PPS, GPIO42 GNSS_RST — those labels are
**module-pin perspective**: the module TX lands on GPIO39 (the board's RX)
and the board TX net is GPIO38, as Heltec's own WiFi_LoRa_32_V4_FactoryTest
(`Serial1.begin(9600, SERIAL_8N1, 39, 38)`) and Meshtastic's `heltec_v4`
variant (`GPS_RX_PIN 39`) confirm; a board-side listener on GPIO38 sees
nothing. Board-side integration for the bench fleet is therefore low-effort.

**ASSUMPTION (resolved 21 December 2026):** the maintainer confirmed against
the purchase record that the bench boards are Heltec WiFi LoRa 32 V4.3,
silkscreen HTIT-WB32LAF, ESP32-S3R2 (NOT the S3R8 variant — so VGNSS_Ctrl is
GPIO34, active-LOW, and GPIO42 is GNSS_RST), SX1262, integrated OLED; the
maintainer fitted L76K modules (Lobamop four-pack, ceramic antennas + 8-pin
adapter cables) to the dedicated SH1.25-8 GNSS ports.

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

## Update — 21 December 2026 (reception proven; RX-pin root cause)

The Lobamop L76K four-pack arrived ahead of its ~22 December estimate, and the
maintainer fitted modules to the dedicated SH1.25-8 GNSS ports of bench boards
(boards confirmed HTIT-WB32LAF V4.3, ESP32-S3R2). The first on-board spike run
captured **0 NMEA sentences**, and a diagnostic sweep (baud 9600/38400/115200;
power via GPIO34 and GPIO42; reset release; wake high/low) also saw zero bytes —
which did **not** establish a hardware fault. Root cause: the spike listened on
**GPIO38, the board→module TX net**, while the module's TX lands on **GPIO39**
(Heltec factory test `Serial1 RX=39, TX=38`; Meshtastic `GPS_RX_PIN 39`; the
datasheet's GNSS_RX/GNSS_TX labels are module-pin perspective).

With the corrected bring-up — VGNSS_Ctrl (GPIO34) low, RST_GPS (GPIO42) low
pulse then high, WAKE_UP (GPIO40) high, ~2 s settle — and RX on GPIO39, the
module produced **4,170 raw bytes / 150 NMEA sentences in 15 s at 9600 baud**,
including `$GPTXT,01,01,01,ANTENNA OPEN` and empty ZDA/GGA (cold start, no
fix). ANTENNA OPEN is **expected and inert**, not a fault: the L76K carrier has
an integrated passive ceramic patch antenna, and Quectel confirms passive
antennas are not detectable (antenna detection measures VDD_RF current, which
is zero for a passive antenna). **GNSS reception is therefore proven on
hardware**; `test_gps_spike.py` and the pin claims in the code/docs were
corrected in the same pass, and the parser now reads GSA/GSV/VTG diagnostics
with a regression pinning ANTENNA OPEN's inertness. Cold/warm TTFF, fix
validity and accuracy measurement (card 06) are underway via a 10-minute
acquisition run; sky view governs fix timing (the antenna is integrated, not
mated separately).

## Update — 22 December 2026 (direction re-confirmed after window-run #1)

Window-run #1 (card 06) added field evidence that GNSS fix acquisition needs good
sky view: at a window, satellites in view rose from 0-2 (indoors) to 6 and C/N0
max rose from 26 to 44 dB-Hz, but only two satellites cleared 35 dB-Hz, so no fix
was acquired and the report was withheld per D03 rather than invented. The maintainer clarified the selection on 22 December 2026: use both onboard GNSS
and phone location, adopting whichever provides the best available fix. The Drive
is a vehicle device with sky view in normal use (driving, parked outdoors), where
onboard GNSS gives precise fixes; indoors or where the vehicle blocks signal,
phone location (WiFi/cell-based, coarser than a GNSS fix) keeps located reporting
and development alive. Where neither source has a fresh fix, D03 withholds the
report rather than inventing one. This best-of-both hybrid is the improvement path
ADR 0007 anticipated; the phone stays optional so D02 standalone operation is
preserved.
Open-question priority 3's direction is confirmed but stays open pending
fix/TTFF/accuracy/BOM evidence (card 06). No gate was flipped and no card was
closed by this re-confirmation.

## Revisit gate

If validation shows GNSS location/time is not reliable enough for D03 under
realistic conditions (poor sky view, heated windscreens, tunnels, parked power
removal), or if module+antenna cost breaks the concept B allowance, revisit:
phone-hybrid improvement returns as fallback per ADR 0007. Cards 06/10/11/12/13
remain open until hardware validation.