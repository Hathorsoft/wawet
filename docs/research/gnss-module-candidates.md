# GNSS module candidates for Drive (bounded desk study)

**Date:** 19 December 2026. **Status:** desk study complete; no part selected;
purchase gated under the no-spend rule. **Labels** per the research index:
**FACT** (primary source), **ASSUMPTION** (unmeasured estimate), **DESIGN
DECISION** (explicit policy), **OPEN QUESTION** (not resolved). Vendor-stated
figures are not measured Wawet results; marketing performance claims are not
Wawet results.

## Question and mandate

The maintainer chose onboard GNSS as the Drive time/location source on
19 December 2026 ([ADR 0012](../architecture/adr/0012-gnss-time-location.md);
card 06 decision comment). The purchase remains gated, so this study answers:
which GNSS module classes fit the frozen requirements, what do they cost and
supply (vendor-stated), and what must be measured after a purchase is
authorised. Bounded desk research only: no purchase, no order, no supplier
contact, no RF, no flash, no board interaction.

## Method and evidence rules

Vendor datasheets, product pages and distributor listings retrieved 19 December
2026 via web search/extract. Every source is registered below with its URL and
access date. Primary documents (vendor datasheets) outrank reseller listings
where they conflict. Currency conversions were not performed; prices are as
listed in the seller's currency. No model-knowledge claims: every figure traces
to a registered source; derived figures are labelled. A citation ledger in the
agent profile cache mirrors the registry (28 sources).

## Requirements from frozen repo documents

| Requirement | Source |
| --- | --- |
| Supplies both position and time | ADR 0012 decision; [product-requirements](../../devices/drive/docs/product-requirements.md) D02/D03 |
| No instant fix: withholding until a fresh fix; time validity explicit | D03; hardware-concepts: "No battery/RTC backup is assumed; startup time and time validity must be handled before sending a report" |
| Poor sky view / heated windscreens must be testable → antenna placement options | [hardware-concepts](../../devices/drive/docs/hardware-concepts.md) GNSS tradeoff; product-requirements SHOULD |
| Receive-only: no UK transmit regulatory burden | [uk-regulatory](uk-regulatory.md) GNSS row |
| Cost band £4–£9 (module + antenna); concept B electronics allowance £16–£28 (±50%, no quotations) | [feature-matrix](../../devices/drive/docs/feature-matrix.md) GNSS row; hardware-concepts |
| Supply continuity for a commercial product | D15; lifecycle evidence in Candidate C |
| Bench-testable: UART NMEA parseable in dependency-free MicroPython; receive-only tests need no RF authorisation or flash | established bench rules |

## Board-side interface

**FACT (Sources 2, 3, 5):** the Heltec WiFi LoRa 32 V4 product pages list
"Added 1.25-2-pin solar panel interface and 1.25-8-pin GNSS interface" as a
key feature, and the V4 datasheet (Rev 4.2.0) lists "Added SH1.25-8Pin GNSS
interface" with the board stated as ESP32-S3R2 + SX1262, form-factor and pin
compatible with the V3 header. The datasheet pin layout assigns GNSS-dedicated
functions on header J3: GPS_RX = GPIO38, GPS_TX = GPIO39, GPS_Wakeup = GPIO40,
GPS_PPS = GPIO41, GPS_RST = GPIO42. The datasheet's GNSS connector figure
suggests the 8-pin order GND, VGNSS_Ctrl (GPIO34), 3V3, GPIO39, GPIO38, GPIO40,
GPIO41, GPIO42. The board's 3.3V rail is rated 500 mA output (datasheet Table
3.3), so a 25–29 mA GNSS module fits comfortably.

**FACT (VGNSS_Ctrl polarity verified 19 December 2026, external):** VGNSS_Ctrl
is **active-LOW** — it gates an AO3401A P-channel MOSFET high-side switch
(Heltec V4.2/V4.3 schematic, Q7), so a LOW gate powers the module. Corroborated
by chiptron.eu's V4 pin guide ("VGNSS_Ctrl - switches on GNSS module power,
logic 0 = on") and an OpenELAB bring-up thread for this board with an L76K
("#define VGNSS_CTRL 34 // LOW = GNSS port powered ON"; driving the pin LOW
enables Q7). Caveat (espboards.dev): the **S3R8 octal-PSRAM variant** consumes
GPIO33-37 for PSRAM and moves GNSS power control to **GPIO42**; the standard
(S3R2) map — which this board's `HTIT-WB32LAF` preset matches — uses GPIO34.
Confirm the PSRAM variant if a fitted module yields no sentences.

**FACT (Sources 4, 16, 24):** Heltec sells an "L76K GNSS Module — QUECTEL L76K
GNSS module with ceramic antenna", listed USD 8.00, interface "1.25mm 8-Pin
SMD, with 8P adapter cable", stated "fully compatible with WiFi LoRa 32 V4 and
Mesh Node T114". Third-party boards advertise L76K plug-and-play compatibility
with the V4/T114 (Sources 16, 24); Meshtastic's LoRa32 V4 page lists the GNSS
interface among connectors (Source 6, context).

**DESIGN DECISION (firmware, future spike):** use the port's UART (GPIO38/39)
at 9600 8N1 — the default for both shortlisted module families — parse NMEA
0183 (GGA for position, RMC for time + fix status for D03 gating), optionally
use PPS (GPIO41) for time discipline, and use RST/Wake/VGNSS_Ctrl for power
gating between fixes. No dependencies: a minimal NMEA sentence parser is
sufficient. Meshtastic already drives L76K-class GNSS on these boards, so
wiring patterns exist upstream (INFERENCE, not imported code).

**OPEN QUESTION:** the exact 8-pin order and UART TX/RX polarity must be
verified against the datasheet figure (Source 5) at integration; the
connector's presence on our specific three boards and their PCB revisions are
unconfirmed ([rnode-v4-verification](rnode-v4-verification.md) records the
revision as unresolved; the boards were not visually inspected). Physical
inspection is the first spike step. (The separate VGNSS_Ctrl power-enable
polarity is now resolved: active-LOW — see the FACT above.)

## Candidate A — Heltec L76K GNSS module (vendor-matched accessory)

**FACT (Source 4):** listed USD 8.00; Quectel L76K with ceramic antenna;
"1.25mm 8-Pin SMD, with 8P adapter cable"; dimension 10.1 × 9.7 × 2.5 mm;
"fully compatible with WiFi LoRa 32 V4 and Mesh Node T114"; packing list one
module. The V4.3-R2 page lists it as a recommended accessory (Source 3).

**FACT (Source 14, Quectel L76K hardware design):** GPS/QZSS L1 C/A, GLONASS
L1 and BeiDou B1I; default constellations GPS+BeiDou; UART only; supply
2.7–3.4 V (typical 3.3 V), I/O voltage = VCC; integrated LNA, SAW, TCXO and
RTC crystal; active antenna detection with short-circuit protection (antenna
status via NMEA); operating −40 to +85 °C; 10.1 × 9.7 × 2.0 mm, 18 LCC pins.
Performance (vendor-stated, GPS+BeiDou, room temperature, all satellites at
−130 dBm per the document's footnotes): acquisition 29 mA, tracking 29 mA,
standby 20 µA, backup 8 µA; sensitivity acquisition −148 dBm, reacquisition
−160 dBm, tracking −162 dBm; TTFF without AGNSS cold 30 s, hot 2 s; with AGNSS
cold 5.5 s, hot 2 s; horizontal position accuracy 2.0 m CEP (50%, 24 h static);
update rate 1 Hz (max 5 Hz); 1PPS typical accuracy < 30 ns @ 1σ; velocity
accuracy 0.1 m/s; dynamics limit 4 g / 18,000 m / 515 m/s. The features table
marks Galileo and SBAS as **not supported** on the L76K.

**FACT (listing conflict):** reseller listings claim Galileo support for the
L76K (Sources 16, 18); the primary hardware-design document does not list
Galileo for the L76K. Treat the listings as unreliable on constellations —
consistent with the research rule that marketing claims are not evidence.

**Availability / prices (as listed 19 December 2026):** heltec.org USD 8.00
(Source 4); AliExpress "L76K GNSS GPS Module 2.8V-4.3V for Heltec V4" USD 7.43,
239 sold, 4.5★/17 reviews (Source 16); RAK12501 L76K module USD 10.50, 500+
sold, 4.7★/45 reviews (Source 17); UK reseller muzi.works USD 12.90 with 8-pin
cable and 15×15 mm ceramic antenna (Source 24); SB Components (UK) L76K GPS
breakout with antenna **£18.00** — bench option with onboard USB-UART (Type C),
CR1220 holder for config/RTC, SH1mm connector and PPS breakout; retailer-listed
specs match the primary document (TTFF cold 30 s autonomous / 5.5 s AGNSS /
hot 2 s; 1PPS < 100 ns; UART 4800–115200, default 9600; 2.0 m CEP; supply 5 V,
operating pin voltage 3.3 V) (Source 15). **OPEN QUESTION:** GBP pricing and
UK shipping for the heltec.org and AliExpress listings were not verified;
confirm at purchase.

**Fit:** best integration match (plugs into the board port, vendor-matched,
adapter cable included); mid cost. L76K backup mode (8 µA) plus the board's
VGNSS_Ctrl enable a power-gated design with ephemeris/RTC holdover via a
backup cell — the feature matrix already prices an RTC investigation at £0–£1
with battery obligations.

## Candidate B — ATGM336H-5N-31 class (low cost)

**FACT (Sources 7, 8):** ZhongKeMicro ATGM336H-5N-31 (AT6558 chip, 9.7 × 10.1
mm, 16.369 MHz crystal, "standard output"); LCSC lists GNSS Type "GPS;BDS" and
the manual's general-order table describes the -31 as "GPS+BDS positioning".
**OPEN QUESTION:** LCSC marketing copy claims whole-constellation support
(BDS/GPS/GLONASS/Galileo/QZSS/SBAS, 32 tracking channels); the manual's variant
table does not clearly map all constellations to the -31. Verify the variant
mapping against the manual table before selection.

**FACT (Sources 7–9, vendor-stated):** supply 2.7–3.6 V (typ 3.3 V); continuous
operation < 25 mA @ 3.3 V; VCC peak 100 mA; Vbat backup 10 µA; three RF
channels; cold-start TTFF 32 s (performance indicators) / ≤35 s (indicators
table; LCSC lists both); hot ≤1 s, recapture ≤1 s; cold capture −148 dBm, hot
capture −156 dBm, recapture −160 dBm, tracking −162 dBm; positioning < 2.5 m
CEP50; NMEA-0183 UART; PPS; EEPROM; antenna detection; antenna open-circuit
3 mA / short-circuit 50 mA; operating −40 to +85 °C; backup battery support.

**FACT (breakout, Sources 9, 10):** generic ATGM336H-5N31 breakouts add a
3.3–5 V board supply, an onboard 3.3 V regulator, configuration EEPROM, backup
cell and an IPEX connector for an external active antenna; listed offers:
Amazon UK £8.48 (aggregator, Source 10; the Amazon UK listing itself carried a
"cannot be dispatched to your selected delivery location" notice at access time
— Source 11), TinyTronics €10.50, Universal-Solder CA$12.95.

**FACT (UK stock evidence, Sources 12, 13):** the newer AT6668 generation of
the same family is stocked in the UK: M5Stack ATOMIC GPS Base v2.0 **£9.60**
(3 left) and M5Stack GPS Module v2.1 with external active antenna **£13.80**
(9 left) at The Pi Hut — 50 channels, < 1.5 m CEP50, cold 23 s / hot 1 s,
tracking −167/−162 dBm, operating ≈28–35 mA at the 5 V board supply, NMEA0183,
baud 115200 (Atomic) / NMEA0183 4.1 up to 10 Hz (v2.1). These are M5Stack form
factors, not V4-port-native, but they evidence UK availability of the chip
class and the newer part's better specs.

**Risks (ASSUMPTION):** low-cost-tier modules carry variant ambiguity, thinner
documentation and clone variance; no vendor-matched connector exists, so an
SH1.25-8P cable/adapter or soldering is needed; documentation quality is below
Quectel/u-blox. Integration effort is higher than Candidate A.

## Candidate C — u-blox MIA-M10Q-00B (premium / production-grade)

**FACT (Sources 19, 25):** u-blox M10 standard-precision SiP; concurrent four
GNSS (GPS/QZSS, GLONASS, Galileo, BeiDou) L1; default configuration
GPS+Galileo+BeiDou B1I with QZSS and SBAS enabled — SBAS includes EGNOS per
the product summary (relevant to UK/Europe); Super-S technology for small
antennas and non-line-of-sight; integrated LNA + SAW in the RF path for passive
antennas (Sources 20, 22); 25 mW continuous tracking (≈7.6 mA at 3.3 V —
derived, **ASSUMPTION**); product summary: acquisition "4 GNSS: 37 mW",
accuracy 1.5 m CEP, cold start 28 s/27 s, sensitivity −163/−167 dBm, nav update
rate up to 10 Hz (4 GNSS), data batching (autonomous tracking up to 10 min at
1 Hz); AssistNow Live/Predictive/Autonomous services (Autonomous runs locally
without a connection); supply 1.76–3.6 V, UART + I2C, S-LGA 4.5 × 4.5 mm,
−40 to +85 °C (Sources 19, 22).

**FACT (lifecycle):** the M8 generation is end-of-life — DigiKey lists ZOE-M8Q-0
as "Obsolete and no longer manufactured" with MIA-M10Q-00B as the
manufacturer-recommended substitute (Source 28); DigiKey MY shows MIA-M10Q-00B
"Part Status: Active" (Source 26). The M10 line is the current
standard-precision family (Sources 20, 26, 27). **OPEN QUESTION:** the
datasheet's document-information block carries a generic NRND note whose
applicable products were not visible in the retrieved extract; confirm current
product status on the u-blox product page before selecting this part.

**FACT (availability / prices, as listed 19 December 2026):** Mouser cut tape
$10.32, stock 0, backorder only (Source 20); DigiKey US out of stock, backorder,
182 past due, estimated in-stock 08-Dec-2026 / 12-Feb-2027, manufacturer lead
time 28 weeks, cut tape $10.31, 1,000-reel $8.425 (Source 21); DigiKey
highlight page shows 2,616 "immediate" at $29.00 — inconsistent with the
product page, treat as stale (Source 27); Symmetry Electronics claims 13,226 in
stock at $29.00 (1 pc) / $14.70 (100) — inconsistent with Mouser/DigiKey stock,
treat as anomalous (Source 23); Spezial (DE) orderable with ~24-week delivery
(Source 22); DigiKey MY shows 1,523 in stock at RM62.57 with 16-week lead time
(Source 26; GBP equivalent not converted). **The stock/price picture is
inconsistent across distributors on one access date — a supply-risk data point
in itself (D15).** Bench options exist: EVK-M101 evaluation kit ($201.53, 25
immediate per Source 27) and a MikroE GNSS 14 click board using the MIA-M10
series (featured product on Source 21).

**Integration reality (FACT + DESIGN DECISION):** the MIA-M10Q is a bare
4.5 × 4.5 mm S-LGA SiP, not breadboard-friendly; bench use needs a carrier
(MikroE click or EVK), and product integration needs carrier + RF layout
(Super-S antenna matching). At prototype pricing the module alone (~$10.32)
exceeds the £4–£9 module+antenna band before carrier and antenna; 1,000-reel
pricing ($8.425) still excludes carrier/antenna. It is the production-grade
power/sensitivity option, not the bench candidate.

## Also observed (not shortlisted)

- Quectel LC76G appears alongside the L76K on AliExpress ($18.45, Source 18);
  details not researched. DigiKey lists Quectel LG77LICMD (in stock 591,
  $11.65) as a substitute for the MIA-M10Q (Source 21).
- Legacy NEO-M8N-class breakouts remain widely cloned on marketplaces; given
  the M8 generation's obsolete status (Source 28) and clone risk (ASSUMPTION),
  they are not recommended for a commercial design.

## Comparison (vendor-stated; prices as listed 19 December 2026)

| Aspect | A — Heltec L76K (vendor accessory) | B — ATGM336H-5N-31 breakout | C — u-blox MIA-M10Q SiP |
| --- | --- | --- | --- |
| V4 port integration | Plug-in, 8P cable included (S4) | Needs SH1.25 cable/adapter (S10) | Bare SiP; carrier needed (S21) |
| Constellations (primary doc) | GPS/QZSS + GLONASS + BeiDou; default GPS+BDS (S14) | GPS+BDS per -31 table (S7/S8) | GPS/QZSS + GLONASS + Galileo + BeiDou + SBAS incl. EGNOS (S19/S25) |
| Tracking current | 29 mA @ −130 dBm, room temp (S14) | < 25 mA @ 3.3 V (S7) | 25 mW tracking (S19); ≈7.6 mA @ 3.3 V (derived) |
| Standby / backup | 20 µA / 8 µA (S14) | Vbat 10 µA (S7) | Data batching 10 min @ 1 Hz; RTC crystal option (S25/S22) |
| TTFF cold (vendor-stated) | 30 s no AGNSS; 5.5 s AGNSS (S14) | 32 s / ≤35 s (S7) | 28 s/27 s (S25); AssistNow Autonomous 3–4 s (S19) |
| Accuracy (vendor-stated) | 2.0 m CEP (S14/S15) | < 2.5 m CEP50 (S7/S9) | 1.5 m CEP (S25) |
| Tracking sensitivity | −162 dBm (S14) | −162 dBm (S7) | −167 dBm (S21/S26) |
| Antenna | On-board ceramic (accessory); active-antenna detection (S4/S14) | IPEX external active on breakouts (S9/S10) | PCB trace or antenna pin; Super-S small-antenna (S21/S25) |
| Price as listed | $8.00 (S4); $7.43 AliExpress (S16); £18.00 SB breakout (S15) | £8.48 Amazon UK offer (S10) | $10.32 CT (S20); $8.425 @1k (S21); listings inconsistent (S23/S27) |
| UK availability | Resellers exist; GBP/shipping unverified (S24) | Amazon UK listing; Pi Hut stocks AT6668 family (S11–S13) | Distributor stock inconsistent; DigiKey MY 1,523 (S26) |
| Lifecycle | Current L76 family (S14) | Current family; variant ambiguity (S7/S8) | Current M10 line; M8 obsolete (S26/S28) |
| Bench usability | Direct to port | Breakout + wiring | Click board / EVK needed (S21/S27) |

## Desk-level ranking (not a selection)

Candidate A is the recommended **first purchase** if the gate lifts:
vendor-matched, lowest integration risk, mid cost, current product. Candidate B
is the cheap A/B comparator (also tests whether the AT6668 generation's better
specs are worth the integration effort). Candidate C is deferred to
production-stage evaluation: best power/sensitivity/constellation profile, but
bare-package integration, inconsistent stock and above-band prototype pricing.
This ranking is desk-level only; selection awaits measurement and maintainer
authorisation.

## What this study does not resolve

- No measurements: TTFF, current and accuracy figures are vendor-stated;
  cold/warm/hot-start and poor-sky-view behaviour need the card 06 evidence
  tests.
- No part selected; purchase gated (no-spend rule).
- GBP equivalents and UK shipping for USD listings not verified.
- Exact PCB revision / connector presence on our three boards unconfirmed
  (physical inspection needed).
- MIA-M10Q current product status (the datasheet's NRND boilerplate scope was
  not visible) — confirm on the u-blox product page before selecting.
- ATGM336H variant→constellation mapping — confirm against the manual table.
- Antenna gain/placement: a measurement task (maintainer constraint); no gain
  claims are made here.
- EMC / combined-product conformity: still open (hardware-concepts).
- 1,000-unit BOM pricing: no supplier quotations obtained (±50% rule).

## Next-step spikes (with authorisation gates)

1. **Physical board inspection** (no RF, no flash — safe now): confirm the
   SH1.25-8P connector's presence on all three boards; record PCB markings and
   revision.
2. **Purchase** (gated — maintainer authorisation; no-spend rule): recommend
   one Heltec L76K module (USD 8.00 listed) as the primary candidate;
   optionally one ATGM336H breakout (~£8.48 listed) for A/B comparison. Verify
   GBP pricing, UK shipping and seller reliability at order time.
3. **Bench firmware spike** (after hardware arrives; receive-only, no RF, no
   flash per established bench rules): UART NMEA parse on GPIO38/39 at
   9600 8N1; GGA/RMC extraction; D03 time-validity gating; cold/warm/hot TTFF
   measurement; tracking-current measurement; antenna placement including a
   heated-windscreen proxy; card 06 evidence pack.
4. **Only then:** module selection decision (update ADR 0012 or a new ADR) and
   a concept B BOM update with real quotations.

## Closing constraints

Nothing was purchased, ordered or dispatched to any supplier; no RF was
transmitted; no board was flashed or touched; no gate was flipped; no Trello
card was marked done. Desk study only.

## Frozen source registry (accessed 19 December 2026)

| # | Source | Title | URL |
| --- | --- | --- | --- |
| 1 | Heltec wiki | WiFi LoRa 32 V4 (V3/V4 comparison context) | https://wiki.heltec.org/docs/devices/open-source-hardware/esp32-series/lora-32/wifi-lora-32-v4 |
| 2 | Heltec | WiFi LoRa 32 V4.3-R8 product page | https://heltec.org/project/wifi-lora-32-v4 |
| 3 | Heltec | WiFi LoRa 32 V4.3-R2 product page | https://heltec.org/project/wifi-lora-32-v4-r2 |
| 4 | Heltec | L76K GNSS Module accessory | https://heltec.org/project/l76-gnss-module |
| 5 | Heltec | WiFi LoRa 32 V4 datasheet (Rev 4.2.0) | https://resource.heltec.cn/download/WiFi_LoRa_32_V4/datasheet/WiFi_LoRa_32_V4.2.0.pdf |
| 6 | Meshtastic | LoRa32 hardware page (V4; context) | https://meshtastic.org/docs/2.7/hardware/devices/heltec-automation/lora32/?heltec=v4 |
| 7 | LCSC | ATGM336H-5N user manual (PDF) | https://datasheet.lcsc.com/datasheet/pdf/a2ecc5cdb9f54271adbb9029e675b2c6.pdf?productCode=C90769 |
| 8 | LCSC | ATGM336H-5N31 product page | https://www.lcsc.com/product-detail/C90770.html |
| 9 | Universal-Solder | ATGM336H-5N31 breakout datasheet | https://www.universal-solder.ca/downloads/UNIVERSAL-SOLDER_26793_ATGM336H-5N31_Datasheet.pdf |
| 10 | Schematik | ATGM336H-5N31 breakout offers | https://www.schematik.io/parts/atgm336h-5n31-gps-bds-mini-breakout-module-gps-bd-13-1-x-15-7-mm |
| 11 | Amazon UK | Aisuoka ATGM336H kit listing | https://www.amazon.co.uk/Aisuoka-Dual-Mode-Replacement-Positioning-Navigation/dp/B0GS8GY7BC |
| 12 | The Pi Hut | M5Stack ATOMIC GPS Base v2.0 | https://thepihut.com/products/atomic-gps-base-v2-0-atgm336h |
| 13 | The Pi Hut | M5Stack GPS Module v2.1 | https://thepihut.com/products/gps-module-v2-1-with-antenna-atgm336h |
| 14 | Quectel | L76K hardware design (PDF V1.0) | https://files.waveshare.com/upload/d/db/Quectel_L76K_Hardware_Design_V1.0.pdf |
| 15 | SB Components (UK) | L76K GPS breakout with antenna | https://shop.sb-components.co.uk/products/l76k-gps-breakout |
| 16 | AliExpress | L76K module for Heltec V4 (KEEPTEEN) | https://www.aliexpress.com/item/1005011770321188.html |
| 17 | AliExpress | RAK12501 L76K module | https://fr.aliexpress.com/item/1005009218970100.html |
| 18 | AliExpress | L76K/LC76G module (Cmorelink) | https://www.aliexpress.com/item/1005009959711679.html |
| 19 | u-blox | MIA-M10Q datasheet (UBX-22015849 R08) | https://content.u-blox.com/sites/default/files/documents/MIA-M10Q_DataSheet_UBX-22015849.pdf |
| 20 | Mouser | MIA-M10Q-00B product page | https://www.mouser.com/en/ProductDetail/u-blox/MIA-M10Q-00B?qs=4ASt3YYao0VBtAexfwtW5Q== |
| 21 | DigiKey US | MIA-M10Q-00B product page | https://www.digikey.com/en/products/detail/u-blox/MIA-M10Q-00B/16034297 |
| 22 | Spezial (DE) | MIA-M10Q-00B | https://www.spezial.com/en/mia-m10q-00b-p54 |
| 23 | Symmetry Electronics | MIA-M10Q-00B | https://www.symmetryelectronics.com/products/u-blox/mia-m10q-00b |
| 24 | muzi.works | Heltec GPS module reseller | https://muzi.works/products/heltec-gps-module-for-mesh-node-t114 |
| 25 | u-blox | MIA-M10 product summary (UBX-21008851) | https://content.u-blox.com/sites/default/files/documents/MIA-M10_ProductSummary_UBX-21008851.pdf |
| 26 | DigiKey MY | MIA-M10Q-00B product page | https://www.digikey.my/en/products/detail/u-blox/MIA-M10Q-00B/16034297 |
| 27 | DigiKey | MIA-M10 series highlight page | https://www.digikey.com/en/product-highlight/u/u-blox/mia-m10-series-gnss-sip-modules |
| 28 | DigiKey | ZOE-M8Q-0 (obsolete; lifecycle evidence) | https://www.digikey.com/en/products/detail/u-blox/ZOE-M8Q-0/7931798 |