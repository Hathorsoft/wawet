# UK radio profile (DRAFT) — integrated Heltec WiFi LoRa 32 V4.3 unit

Status: **DRAFT** — desk deliverable for task 05 / gate 05, dated 18 December 2026 and
deepened the same day against full primary sources: Ofcom **IR 2030** (licence-exempt
SRDs, published 23 October 2026) and ETSI **EN 300 220-2 V3.3.1 (2025-03)**. This is
**not** a transmitter configuration, **not** a claim of certification, and **not**
permission to transmit. Finalisation is blocked on (a) the 868 MHz antenna gain
measurement (stays a measurement task) and (b) a written qualified-lab assessment
(deferred — lab spend on hold per the maintainer, 18 Dec 2026). Maintainer sign-off is
required before the profile is approved or used. GB route only; the Northern Ireland /
EEA routes are separate and are not covered here.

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

Desk review grounded in the **full primary sources** — Ofcom IR 2030 (licence-exempt
SRDs, published 23 October 2026) and ETSI EN 300 220-2 V3.3.1 (2025-03) — plus the
repo research docs (feasibility-gates.md §05, uk-regulatory.md,
mcu-consolidation-feasibility.md, rnode-v4-verification.md) and vendor/reseller antenna
documentation. Nothing purchased, transmitted or flashed. Evidence labels: **FACT**
(cited to a source), **VENDOR-CLAIM** (unverified vendor/reseller figure), **ESTIMATE**,
**UNRESOLVED** (needs measurement or qualified assessment).

Reconciliation note: the repo's uk-regulatory.md extract was "checked 4 October 2026"
and so predates the current IR 2030 (23 October 2026). The applicable row
(IR2030/1/16, 868.0–868.6 MHz, 25 mW e.r.p.) is unchanged between them; this profile
cites the current IR 2030. uk-regulatory.md could note the current revision.

## Source registry (frozen 18 December 2026)

| Source | Locator | Accessed | Used for |
| --- | --- | --- | --- |
| Ofcom IR 2030, licence-exempt SRDs (published 23 Oct 2026) | https://www.ofcom.org.uk/siteassets/resources/documents/spectrum/interface-requirements/ir-2030.pdf | 18 Dec 2026 (full text) | IR2030/1/16 row + duty-cycle definition |
| ETSI EN 300 220-2 V3.3.1 (2025-03) | https://www.etsi.org/deliver/etsi_en/300200_300299/30022002/03.03.01_60/en_30022002v030301p.pdf | 18 Dec 2026 (web) | Band M access/power/bandwidth; polite spectrum access |
| EU OJ designation 2025/2499 (EN 300 220-2 V3.3.1, cited 11 Dec 2025) | EU RED OJ listing (via web) | 18 Dec 2026 (web) | harmonised-standard designation |
| GB designated standards, notice 0130/26 (21 Jan 2026) | https://assets.publishing.service.gov.uk/media/696f8590c0f4afaa9536a0be/ds-0130-26-radio-equipment-notice.pdf | 18 Dec 2026 (web) | GB designation of EN 300 220-2 V3.3.1 |
| Heltec WiFi LoRa 32 V4.3.1 datasheet | https://resource.heltec.cn/download/WiFi_LoRa_32_V4/datasheet/WiFi_LoRa_32_V4.3.1_Datasheet.pdf | 18 Dec 2026 (web) | HTIT-WB32LAF module, 28±1 dBm, 863–928 MHz |
| FCC antenna declaration 2A2GJ-HTIT | https://fcc.report/FCC-ID/2A2GJ-HTIT/5805941.pdf | 18 Dec 2026 (web) | US-band internal LoRa antenna gain (3.0 dBi, 902–915 MHz) |
| Hexaspot product listing | https://hexaspot.com/products/heltec-wifi-lora-32-v4 | 18 Dec 2026 (web) | reseller claim: included EU868 antenna 2.6 dBi |

Web-sourced rows were read from search results / extracted text, not full-document
verification; primary-document sign-off is a qualified-assessment item.

## Primary-source extracts (accessed 18 December 2026)

**IR 2030 (23 Oct 2026), row IR2030/1/16 — Non-specific short-range devices, 868.0–868.6 MHz:**

- Maximum transmit power: **25 mW e.r.p.**
- Channel access and occupation rules (verbatim): *"Techniques to access spectrum and
  mitigate interference that provide at least equivalent performance to the techniques
  described in designated standards specified in the Notices of publication (See Section
  4) must be used. Requirements on techniques to access spectrum and mitigate
  interference applies. Alternatively, a duty cycle limit of ≤ 1% applies."*
- Informative reference: **EN 300 220**. Comment to application: "Equipment may be used
  airborne."
- IR 2030 duty-cycle definition (verbatim): *"'duty cycle' means the ratio, expressed as
  a percentage, of Σ(Ton)/(Tobs) where Ton is the 'on' time of a single transmitter
  device and Tobs is the observation period… Unless otherwise specified… Tobs is a
  continuous one hour period and Fobs is the applicable frequency band."*

**ETSI EN 300 220-2 V3.3.1 (2025-03), band M (868.000–868.600 MHz), non-specific SRD:**

- Maximum e.r.p.: **25 mW**. Channel access and occupation rules: **"≤ 1 % duty cycle or
  polite spectrum access."** Maximum occupied bandwidth: **600 kHz**.
- "Polite spectrum access" is the standard's term for listen-before-talk with adaptive
  frequency agility (AFA) or equivalent mitigation, with timing parameters in clause
  4.6.3; the duty-cycle limit does not apply to equipment employing it where permitted
  (cf. the standard's exemption for a "listen before talk facility with AFA or equivalent
  mitigation method"). Exact definition/parameters are a lab-confirmation item.
- Designation: cited in EU OJ 2025/2499 (11 Dec 2025); designated for GB by notice
  0130/26 (21 Jan 2026). The older EN 300 220 reference in uk-regulatory.md is not a
  verified current designation.

## Proposed profile (binding) — DRAFT

| Parameter | Value | Basis / label |
| --- | --- | --- |
| Device role | Integrated Heltec WiFi LoRa 32 V4.3 (HTIT-WB32LAF module: ESP32-S3R2 + SX1262); MCU + LoRa on one board | FACT (MCU-consolidation architecture) |
| Region / route | Great Britain. NI/EEA routes separate, not covered. | FACT (uk-regulatory.md) |
| Classification | GB non-specific SRD (IR2030/1) | FACT (IR 2030) |
| Frequency | 868.3 MHz centre, inside IR2030/1/16 band 868.0–868.6 MHz (= EN 300 220-2 band M) | FACT |
| Bandwidth | 125 kHz (campaign); band M maximum occupied bandwidth 600 kHz — 125 kHz fits | FACT |
| IR2030 row | 1/16: 868.0–868.6 MHz, 25 mW e.r.p.; spectrum-access technique equivalent to the designated standard, or ≤1% duty cycle | FACT (IR 2030, 23 Oct 2026) |
| Conducted-power ceiling | Project ceiling 10 dBm conducted (bench trials at 5 dBm); regulatory ceiling 25 mW e.r.p. | FACT (feasibility-gates.md §05) |
| Antenna | Supplied 868 MHz antenna (IPEX/U.FL); project ceiling ≤2 dBi + documented feed loss | **UNRESOLVED — gain unverified; see below** |
| Access method | Polite spectrum access (LBT + AFA or equivalent) **or** ≤1% duty cycle. Campaign used fixed-frequency 868.3 MHz + LBT; qualifying as "polite spectrum access" likely needs AFA/equivalent added, or reliance on the ≤1% duty-cycle route — lab to confirm | ESTIMATE / UNRESOLVED (lab) |
| Standard | EN 300 220-2 V3.3.1 (2025-03); EU OJ 2025/2499; GB notice 0130/26 | FACT |
| 2.4 GHz (WiFi/BLE) | If enabled: EN 300 328 V2.2.2, separate assessment. WiFi credentials are not stored; BLE is future work (task 16). | FACT (device config); separate assessment if enabled |

Tested bench configuration for reference: 868.3 MHz, SF8/125 kHz, coding rate 4/5,
5 dBm conducted, listen-before-talk (three-node campaign, 18 Dec 2026). Spreading factor
is not a regulatory binding parameter; it affects airtime and the duty-cycle budget,
which task 08 measures.

## EIRP (provisional)

EIRP = conducted output + antenna gain − feed loss. At the project ceiling, 10 dBm
conducted + ≤2 dBi antenna → ≤12 dBm e.r.p. (~16 mW e.r.p.), below the 25 mW (14 dBm)
e.r.p. regulatory ceiling with margin. Bench trials at 5 dBm conducted → ~7 dBm e.r.p.
(~5 mW) with a ≤2 dBi antenna, well within limits. Even at the reseller-claimed ~2.6 dBi,
10 dBm + 2.6 dBi → ~12.6 dBm e.r.p. (~18 mW), still under 25 mW e.r.p. — though over the
project's ≤2 dBi antenna cap. **This EIRP is provisional**: the antenna gain is
unverified, so it cannot be finalised until the gain is measured. Conducted output alone
is not radiated power; actual ERP/EIRP must be checked, not assumed.

## Antenna gain — desk findings (blocks finalisation)

The supplied antenna's gain at 868 MHz is **not verified**. Desk research found only
unverified, band/config-specific claims:

- **2.39 dBi** — US-band (915 MHz) datasheet value already recorded in the repo
  (feasibility-gates.md). US-band only; not applicable to 868 MHz.
- **~2.6 dBi (EU868)** — reseller listing for the included 868 MHz antenna (Hexaspot,
  accessed 18 Dec 2026). VENDOR-CLAIM, unverified.
- **3.0 dBi** — FCC antenna declaration for an *internal* LoRa antenna, 902.3–914.9 MHz
  (US band) (fcc.report 2A2GJ-HTIT). US band and an internal-antenna configuration;
  not the supplied external antenna.

**No Heltec-verified gain figure at 868 MHz for the supplied antenna was found.**
Consequences:

1. The ~2.6 dBi EU868 reseller claim **exceeds** the proposed ≤2 dBi UK antenna ceiling.
   If accurate, the supplied antenna does not meet the project ceiling (e.r.p. would
   still be under 25 mW, but the antenna cap is breached).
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
- **Access-route confirmation — narrowed but not closed:** IR2030/1/16 + EN 300 220-2
  require polite spectrum access (LBT + AFA/equivalent) or ≤1% duty cycle. Whether the
  device's fixed-frequency LBT qualifies as "polite spectrum access" (which needs
  AFA/equivalent) or should rely on the ≤1% duty-cycle route is a lab/qualified item.
- **Standard-edition freeze** — EN 300 220-2 V3.3.1 is identified and OJ/GB-designated;
  exact withdrawal dates to be confirmed with the lab.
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
2. **Access route:** does the device's fixed-frequency LBT qualify as "polite spectrum
   access" (EN 300 220-2 pairs it with AFA/equivalent), or should the product rely on
   the ≤1% duty-cycle route? (Lab / qualified.) — *narrowed by the primary sources, not
   closed.*
3. ~~Is the complete IR2030/1/16 row frozen and current?~~ **Resolved 18 Dec 2026:**
   IR2030/1/16 (868.0–868.6 MHz, 25 mW e.r.p., access technique or ≤1% duty) confirmed
   against IR 2030 published 23 October 2026.
4. Does the supplied antenna meet the ≤2 dBi project ceiling at 868 MHz, or is a
   lower-gain antenna required? (Measurement + maintainer decision.)
5. What are the exact occupied bandwidth and actual ERP at the tested SF8/125 kHz
   configuration? (Lab / task 08.) — *band M maximum is 600 kHz, so 125 kHz fits; actual
   ERP still to be measured.*
6. If BLE/WiFi is enabled in the product, does the EN 300 328 V2.2.2 assessment apply?
   (Future / task 16.)

## Closing constraints

Nothing was purchased, transmitted or flashed for this study. No gate was flipped;
task 05 and gate 05 remain open. This is a draft desk deliverable — not a certification
claim, not a transmitter configuration, not permission to transmit. Regulatory
verification (qualified-lab assessment), the 868 MHz antenna-gain measurement, and
maintainer sign-off are all required before this profile is approved or used for any
radiating work beyond the authorised bench trials.