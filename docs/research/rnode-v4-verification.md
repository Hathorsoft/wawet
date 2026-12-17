# RNode V4.3 desk verification

**Date:** 17 December 2026. Desk research for task 02 / Trello card 02, using
the maintainer hardware inventory recorded in
[standalone-host-bench.md](standalone-host-bench.md): 3x Heltec WiFi LoRa 32
V4.3 (maintainer-reported: ESP32-S3R2, SX1262, OLED, 863-870 MHz) and 1x Seeed
Studio XIAO nRF52840 + Wio-SX1262 Kit. No board was flashed, no RF was
transmitted, nothing was purchased, and no restricted RNS/LXMF or GPLv3 RNode
firmware source was retrieved or reviewed; only public release pages, READMEs,
vendor documentation and community pages listed below.

## Frozen sources

Sources were opened on 17 December 2026. They establish documented features of
upstream projects and vendor boards, not Wawet performance. Mutable pages
should be re-frozen with retrieval date when assembling actual bench evidence.

| # | Source | Title | URL |
| --- | --- | --- | --- |
| 1 | GitHub releases (primary, upstream) | Releases · markqvist/RNode_Firmware | https://github.com/markqvist/RNode_Firmware/releases |
| 2 | Codeberg mirror README | RNode_Firmware (public mirror; stable reference, bugfix/security updates only) | https://codeberg.org/Reticulum/RNode_Firmware |
| 3 | RNS manual (vendor documentation) | Communications Hardware — Reticulum Network Stack 1.6.1 documentation | https://reticulum.network/manual/hardware.html |
| 4 | Heltec product page (vendor) | WiFi LoRa 32 V4.3.1 ESP32-S3 & SX1262 Board | https://heltec.org/project/wifi-lora-32-v4 |
| 5 | Heltec datasheet PDF (vendor) | WiFi LoRa 32 V4 datasheet, V4.2.0 | https://resource.heltec.cn/download/WiFi_LoRa_32_V4/datasheet/WiFi_LoRa_32_V4.2.0.pdf |
| 6 | Heltec wiki (vendor) | WiFi LoRa 32 V4 — Heltec Docs | https://wiki.heltec.org/docs/devices/open-source-hardware/esp32-series/lora-32/wifi-lora-32-v4/ |
| 7 | Meshtastic hardware docs (community, not vendor) | HELTEC LoRa32 | https://meshtastic.org/docs/hardware/devices/heltec-automation/lora32/ |
| 8 | Community Edition fork README | liberatedsystems/RNode_Firmware_CE | https://github.com/liberatedsystems/RNode_Firmware_CE |

## Findings

| Item | Status | Evidence / remaining work |
| --- | --- | --- |
| Heltec V4.3 supported by frozen upstream RNode firmware | **FACT** | Source 1: release 1.86 (assets dated 2026-04-24) states "Added support for Heltec V4.3 boards with the new PA/LNA combo FEM"; release 1.84 states "Added support for Heltec V4 boards" and "Added support for devices with LoRa PAs and LNAs"; release 1.85 (hotfix 2025-11-22) adds WiFi/Ethernet host connectivity on ESP32-S3 RNodes. V4.3 therefore requires firmware >= 1.86. |
| Exact installer mapping for V4/V4.3 (rnodeconf model ID and firmware archive name) | UNRESOLVED | The frozen public sources reviewed do not publish the V4/V4.3 rnodeconf model-ID-to-archive mapping (the repo record in [feasibility-gates.md](feasibility-gates.md) covers only the RNS 1.5.5 mappings it observed: T3S3 0xA6 and Heltec v3 0xCA). Confirm via `rnodeconf` against the actual boards at the radio stage; do not infer a mapping. |
| Owned-board exact PCB revision and markings | UNRESOLVED | Maintainer statement only ("V4.3, ESP32-S3R2"); vendor naming spans V4 / V4.2.0 / V4.3 / V4.3.1 / V4.3-R8 across sources 1, 4, 5, 7. Physical inspection is not possible remotely; record board markings and revision when the boards are at a machine. |
| MCU and radio match the V4 family | **FACT** | Source 5 (datasheet): master chip ESP32-S3R2, LoRa chip SX-1262; source 6 (wiki): ESP32-S3R2 + SX1262, high-power (28 dBm) and low-power (22 dBm) versions; source 7 lists the V4 MCU as ESP32-S3R2. Matches the maintainer-reported ESP32-S3R2 + SX1262. |
| 863-870 MHz variant covers the proposed 868.3 MHz profile centre | **FACT** | 863 <= 868.3 <= 870 MHz. Source 7 lists V4 frequency options "863 - 870 MHz" and "902 - 928 MHz"; sources 4 and 5 list wider 863-928 MHz high-power ranges. The owned boards are not 915 MHz variants, satisfying the "Never substitute a 915 MHz variant" rule in [feasibility-gates.md](feasibility-gates.md) section 02. |
| Supplied LoRa antenna connector | **FACT** | Sources 4, 5, 7: LoRa antenna via IPEX1.0 / U.FL connector (the V4 also has a 2.4 GHz FPC/IPEX antenna for Wi-Fi, which is not the LoRa antenna). |
| Supplied LoRa antenna gain | UNRESOLVED | Not stated in any vendor source reviewed (4, 5, 6). The repo rule stands: "Unknown antenna gain blocks use" ([feasibility-gates.md](feasibility-gates.md) section 05). Obtain the gain from the vendor or measure/document the supplied antenna before any profile use; the supplied antenna is not compliance. |
| V4.3 PA/LNA output ceiling vs the proposed conducted ceiling | **FACT** (constraint recorded) | Source 1 (V4.3 has a PA/LNA combo FEM); sources 4 and 6 document 28 dBm high-power / 22 dBm low-power versions for the V4 family. The proposed UK profile ceiling is 10 dBm conducted with antenna gain no greater than 2 dBi ([feasibility-gates.md](feasibility-gates.md) section 05). The boards must be configured within the agreed ceiling at the radio stage; the default maximum is far above it. This is a configuration constraint, not a disqualifier for owned hardware. |
| XIAO nRF52840 + Wio-SX1262 RNode support | UNRESOLVED | Upstream added the SeeedStudio XIAO **ESP32-S3** (with Wio-SX1262) in firmware 1.82 (source 1); the mirror list (source 2) and the RNS manual auto-installer list (source 3) include that ESP32-S3 kit and RAK4631/T-Echo/T114 (nRF52) boards, but not a XIAO nRF52840 variant. The Community Edition board table (source 8) also lists no XIAO nRF52840. The kit remains a constrained-endpoint candidate only; no compatible Wawet/RNS endpoint is demonstrated ([standalone-host-bench.md](standalone-host-bench.md)). |
| Pinned RNS 1.5.5 rnodeconf V4 mapping | **FACT** (repo record) | [feasibility-gates.md](feasibility-gates.md) section 02 records the installed RNS 1.5.5 `rnodeconf` mappings (T3S3 0xA6 -> `rnode_firmware_t3s3.zip`, Heltec v3 0xCA -> `rnode_firmware_heltec32v3.zip`) and the design decision preferring two identical Heltec LoRa32 v3.0 units. That pinned environment predates V4/V4.3 targets. Source 2 states firmware 1.82 requires rnodeconf >= 2.4.1 (and the Codeberg README's "latest release ... 1.82" line lags the GitHub releases page, which shows 1.84-1.86; both recorded verbatim, the discrepancy noted, not resolved). Implication: flashing V4.3 boards later requires a newer frozen rns/rnodeconf release than the pinned spike environment. That version decision is deferred to the radio stage; nothing was installed or upgraded for this check. |

## Consequence for task 02

**INFERENCE (not a decision):** the three owned Heltec WiFi LoRa 32 V4.3 boards
are plausible candidates for the two regional radio units, because upstream
RNode firmware 1.86 supports the V4.3 PA/LNA boards and the 863-870 MHz variant
covers the proposed 868.3 MHz profile centre. Using them instead of purchasing
two Heltec LoRa32 v3.0 units would change the recorded design decision and the
card's "current delivered two-unit quotations" requirement; that is a maintainer
decision, not an agent inference. Remaining unresolved items before the owned
boards could be selected: physical PCB-revision check, supplied-antenna gain
documentation (unknown gain blocks profile use), and the exact installer mapping
confirmation at the radio stage. Prerequisites 04 and 05 are unchanged, no gate
is closed by this verification, and the delivered-quote question stays open for
the maintainer. No board was flashed, no RF was transmitted, nothing was
purchased, and no outreach was performed.

## Maintainer antenna observation — 17 December 2026

The maintainer inspected a supplied LoRa antenna and reported: a
heat-shrink-covered helical whip antenna with a short coaxial cable and
U.FL/IPEX1.0 connector; the radiating element is approximately 45-50 mm using
the board as a scale reference, physically shortened versus a full quarter-wave
868 MHz element (approximately 86 mm). The maintainer could not find a
manufacturer-confirmed gain in Heltec's documentation; the maintainer's own
estimate is 0-2 dBi with verified gain unknown, linear polarisation and an
approximately omnidirectional pattern.

Status: the estimate is consistent with the proposed profile's "antenna gain no
greater than 2 dBi" ceiling, but it is not a verified gain. The recorded rule
stands: unknown antenna gain blocks profile use. Obtain vendor confirmation or
a measured gain before any profile use; the supplied antenna is not compliance.
