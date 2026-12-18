# UK radio profile (DRAFT) — integrated Heltec WiFi LoRa 32 V4.3 unit

Status: **DRAFT** — desk deliverable for task 05 / gate 05, dated 18 December 2026.
This is **not** a transmitter configuration, **not** a claim of certification, and
**not** permission to transmit. Finalisation is blocked on (a) the 868 MHz antenna
gain measurement (stays a measurement task) and (b) a written qualified-lab
assessment (deferred — lab spend on hold per the maintainer, 18 Dec 2026). Maintainer
sign-off is required before the profile is approved or used. GB route only; the
Northern Ireland / EEA routes are separate and are not covered here.

## Question and motivation

Task 05 (UK profile and conformity review) requires a regional radio profile for the
integrated Heltec WiFi LoRa 32 V4.3 unit (MCU + LoRa on one board — the
MCU-consolidation product architecture) before further radiating work and to inform
the commercial-conformity path. Maintainer posture (18 Dec 2026): ultimately a
commercial product if viable, so a qualified conformity assessment will eventually be
required; lab spend is deferred until a viable product and commercial success are
confirmed, so the qualified-lab-assessment item is deprioritised/deferred (not
cancelled). The zero-cost desk work — this profile plus the antenna-gain analysis —
continues and gates the authorised RF trial.

## Method

Desk review grounded in the repo research docs (feasibility-gates.md section 05,
uk-regulatory.md, mcu-consolidation-feasibility.md, rnode-v4-verification.md), the
primary sources they cite (Ofcom IR2030, GB designated-standards notice 0130/26), and
vendor/reseller antenna documentation retrieved by web search. Nothing purchased,
transmitted or flashed. Evidence labels: **FACT** (cited to a source), **VENDOR-CLAIM**
(unverified vendor/reseller figure), **ESTIMATE**, **UNRESOLVED** (needs measurement or
qualified assessment).

## Source registry (frozen 18 December 2026)

| Source | Locator | Accessed | Used for |
| --- | --- | --- | --- |
| Ofcom IR2030 (via uk-regulatory.md, checked 4 Oct 2026) | https://www.ofcom.org.uk/__data/assets/pdf_file/0028/84970/ir-2030.pdf | row extracts as recorded in uk-regulatory.md | SRD rows 1/16, 1/17, 1/19 |
| Ofcom SRD entry point | https://www.ofcom.org.uk/spectrum/radio-equipment/short-range-devices | — | links the current IR2030 |
| GB designated standards, notice 0130/26 (21 Jan 2026) | https://assets.publishing.service.gov.uk/media/696f8590c0f4afaa9536a0be/ds-0130-26-radio-equipment-notice.pdf | 18 Dec 2026 (web) | EN 300 220-2 V3.3.1 and EN 300 328 V2.2.2 designations |
| Heltec WiFi LoRa 32 V4.3.1 datasheet | https://resource.heltec.cn/download/WiFi_LoRa_32_V4/datasheet/WiFi_LoRa_32_V4.3.1_Datasheet.pdf | 18 Dec 2026 (web) | HTIT-WB32LAF module, 28±1 dBm, 863–928 MHz |
| FCC antenna declaration 2A2GJ-HTIT | https://fcc.report/FCC-ID/2A2GJ-HTIT/5805941.pdf | 18 Dec 2026 (web) | US-band internal LoRa antenna gain (3.0 dBi, 902–915 MHz) |
| Hexaspot product listing | https://hexaspot.com/products/heltec-wifi-lora-32-v4 | 18 Dec 2026 (web) | reseller claim: included EU868 antenna 2.6 dBi |

Web-sourced rows were read from search results, not full-document verification;
primary-document verification is a qualified-assessment item.

## Proposed profile (binding) — DRAFT

| Parameter | Value | Basis / label |
| --- | --- | --- |
| Device role | Integrated Heltec WiFi LoRa 32 V4.3 (HTIT-WB32LAF module: ESP32-S3R2 + SX1262); MCU + LoRa on one board | FACT (MCU-consolidation architecture) |
| Region / route | Great Britain. NI/EEA routes separate, not covered. | FACT (uk-regulatory.md) |
| Classification | GB non-specific SRD | FACT (feasibility-gates.md §05 assumption) |
| Frequency | 868.3 MHz centre, inside IR2030/1/16 band 868.0–868.6 MHz | FACT (campaign config; IR2030 row) |
| Bandwidth | 125 kHz; occupied bandwidth must fit the row | FACT (campaign config); occupied-BW check = lab |
| IR2030 row | 1/16: 868.0–868.6 MHz, 25 mW e.r.p., required spectrum-access technique or alternative ≤1% duty cycle | FACT (uk-regulatory.md extract); complete row + continuation to be frozen by lab |
| Conducted-power ceiling | Project ceiling 10 dBm conducted (bench trials at 5 dBm); regulatory ceiling 25 mW e.r.p. | FACT (feasibility-gates.md §05) |
| Antenna | Supplied 868 MHz antenna (IPEX/U.FL); project ceiling ≤2 dBi + documented feed loss | **UNRESOLVED — gain unverified; see below** |
| Access method | LBT/CCA (spectrum-access technique) or ≤1% duty cycle — which route applies and its enforcement is a lab item | UNRESOLVED (lab) |
| Standard | EN 300 220-2 V3.3.1 (non-specific SRD spectrum access) per notice 0130/26 (21 Jan 2026); edition/withdrawal to be confirmed with the lab | FACT (notice 0130/26); confirmation = lab |
| 2.4 GHz (WiFi/BLE) | If enabled: EN 300 328 V2.2.2, separate assessment. WiFi credentials are not stored; BLE is future work (task 16). | FACT (device config); separate assessment if enabled |

Tested bench configuration for reference: 868.3 MHz, SF8/125 kHz, coding rate 4/5,
5 dBm conducted, listen-before-talk (three-node campaign, 18 Dec 2026). Spreading
factor is not a regulatory binding parameter; it affects airtime and the duty-cycle
budget, which task 08 measures.

## EIRP (provisional)

EIRP = conducted output + antenna gain − feed loss. At the project ceiling, 10 dBm
conducted + ≤2 dBi antenna → ≤12 dBm e.r.p. (~16 mW e.r.p.), below the 25 mW (14 dBm)
e.r.p. regulatory ceiling with margin. Bench trials at 5 dBm conducted → ~7 dBm e.r.p.
(~5 mW) with a ≤2 dBi antenna, well within limits. **This EIRP is provisional**: the
antenna gain is unverified, so it cannot be finalised until the gain is measured
(see below). Conducted output alone is not radiated power; actual ERP/EIRP must be
checked, not assumed.

## Antenna gain — desk findings (blocks finalisation)

The supplied antenna's gain at 868 MHz is **not verified**. Desk research found only
unverified, band/config-specific claims:

- **2.39 dBi** — US-band (915 MHz) datasheet value already recorded in the repo
  (feasibility-gates.md §"RF-trial authorisation"). US-band only; not applicable to
  868 MHz.
- **~2.6 dBi (EU868)** — reseller listing for the included 868 MHz antenna (Hexaspot,
  accessed 18 Dec 2026). VENDOR-CLAIM, unverified.
- **3.0 dBi** — FCC antenna declaration for an *internal* LoRa antenna, 902.3–914.9 MHz
  (US band) (fcc.report 2A2GJ-HTIT). US band and an internal-antenna configuration;
  not the supplied external antenna.

**No Heltec-verified gain figure at 868 MHz for the supplied antenna was found.**
Two consequences:

1. The ~2.6 dBi EU868 reseller claim **exceeds** the proposed ≤2 dBi UK antenna
   ceiling. If accurate, the supplied antenna does not meet the project ceiling (and
   EIRP at 10 dBm conducted would be ~12.6 dBm — still under 25 mW e.r.p. but over the
   project antenna cap).
2. Per feasibility-gates.md ("Unknown antenna gain blocks use" and "a measured gain is
   required before the EIRP/regional profile can be finalised"), an **868 MHz gain
   measurement is required** before this profile can be finalised. That stays a
   measurement task needing lab equipment; lab spend is deferred.

## What this does NOT resolve

- **Qualified-lab assessment** of classification, the complete IR2030 row, spectrum-access
  enforcement, antenna/power tolerances, radio/EMC/safety standards, and whole-product
  tests — deferred (lab spend on hold). No approved profile or radiating test setup
  exists.
- **868 MHz antenna-gain measurement** (with feed loss) — required to finalise the
  antenna binding and the EIRP; stays a measurement task.
- **Access-route confirmation** — whether the device's LBT/CCA satisfies IR2030/1/16's
  "required spectrum-access technique", or whether the ≤1% duty-cycle route applies.
- **Standard-edition freeze** — EN 300 220-2 V3.3.1 edition and withdrawal dates to be
  confirmed with the lab; the older EN 300 220 reference in uk-regulatory.md is not a
  verified current designation.
- **NI/EEA routes** — a GB route does not carry over; separate assessment required.
- **2.4 GHz (WiFi/BLE)** — separate EN 300 328 V2.2.2 assessment if enabled.
- **Maintainer sign-off** — this is a draft; approval needs the maintainer (and, for
  market release, a qualified assessment).

## Recommended next steps (with the approvals each needs)

1. **Measure the supplied antenna gain at 868 MHz** (with feed loss) — needs lab
   equipment / a qualified lab; approval + spend currently deferred.
2. **Qualified-lab assessment** (classification, complete IR2030 row, access
   enforcement, tolerances, whole-product tests) — needs a qualified lab; deferred.
3. **Maintainer sign-off** of the finalised profile — needs the maintainer.
4. Only then: finalise the profile, which unblocks task 08 (airtime/duty-cycle) and the
   commercial-conformity path.

## Open questions

1. What is the supplied antenna's measured gain at 868 MHz, including feed loss?
   (Measurement; blocks finalisation.)
2. Does the device's LBT/CCA implementation satisfy IR2030/1/16's spectrum-access
   technique requirement, or does the ≤1% duty-cycle route apply? (Lab.)
3. Is the complete IR2030/1/16 row, with continuation, frozen and current? (Lab.)
4. Does the supplied antenna meet the ≤2 dBi project ceiling at 868 MHz, or is a
   lower-gain antenna required? (Measurement + maintainer decision.)
5. What are the exact occupied bandwidth and actual ERP at the tested SF8/125 kHz
   configuration? (Lab / task 08 airtime.)
6. If BLE/WiFi is enabled in the product, does the EN 300 328 V2.2.2 assessment apply?
   (Future / task 16.)

## Closing constraints

Nothing was purchased, transmitted or flashed for this study. No gate was flipped;
task 05 and gate 05 remain open. This is a draft desk deliverable — not a certification
claim, not a transmitter configuration, not permission to transmit. Regulatory
verification (qualified-lab assessment), the 868 MHz antenna-gain measurement, and
maintainer sign-off are all required before this profile is approved or used for any
radiating work beyond the authorised bench trials.