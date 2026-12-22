# Wawet project plan and Gantt chart

**Current status — 4 October 2026:** task 01 is complete for the bounded reviewed scope; see the [adopted maintainer decision](research/distribution-decision.md). Original Wawet work and optional user-installed RNS research continue with conditions; upstream redistribution and commercial bundles remain unapproved. G01 decision is GO (maintainer, 18 Dec 2026): proceed to the MVP build phase; the MCU-consolidation architecture (no separate Linux SBC) is demonstrated viable by the three-node Heltec LoRa campaign (6/6 delivered); cards 03/05/14/15 closed MVP-complete with certification/lab/measurement evidence deferred post-MVP; gates 02 and 04 resolved, gates 03 and 05 open pending that evidence; bundled-image approval still withheld. Earlier pending-adoption, mandatory-review and uncommitted-status entries below are historical. The maintainer subsequently authorised committing and pushing this decision package.

Initial snapshot: **4 October 2026**, inspected at HEAD `29bccc6`. A01 review
completed on the same date; research is now committed at `ae4ba6e` and `e42ae0e`.
One maintainer, working in free time. This is a dependency-led sequence, **not a dated delivery
schedule or an effort estimate**. There are no deadlines or purchasing commitments.

As at this 4 October snapshot the prototype investment decision was **HOLD** and
gates 02–05 were open; the current status above supersedes both (G01 is **GO** and
gates 02 and 04 are resolved).
Completed local experiments are preparation, not physical-host, radio or product
acceptance. Evidence below includes archived repository records and the A01 local
rechecks; no physical-host or radio measurements are implied. Original project
history is preserved.

## How to read and maintain this plan

- **Committed**: a recorded Git milestone, with its actual commit date/hash.
- **Local uncommitted**: completed local work present in modified or untracked files
  when recorded; review/check/commit is required before treating it as a baseline.
- **Open**: remaining work, including partially prepared backlog gates.
- **Gate**: a future explicit go/hold/revise decision; a chart diamond is not approval.
- **Conditional**: optional expansion after the core product; each track has its own gate.
- **Deferred**: unscheduled scope, shown in the register only.

Future axis labels **S001–S053 mean work stages**. Mermaid requires dates:
its future chart uses synthetic ordinal days from 1970-01-01 solely to render
stage numbers. These source dates and bar lengths have **no calendar, duration,
lead-time or effort meaning**. A gate may pause progression indefinitely.

For conditional expansion, only the chosen track and its own gate are required;
unselected expansion rows can be skipped and stages renumbered.

Read the future chart top to bottom. It proposes one maintainer's execution order;
prerequisites in the register govern eligibility, not merely the preceding row.
Historically, 01 and 05 spanned other stages to show external review waiting while eligible work
continues; that overlap is not extra maintainer capacity or an estimated wait.
Unused stages 12–14 reserve room for the review outcomes without introducing new
work. Reviews can finish earlier or later; renumber the sequence when evidence changes.

After A02, licensing review, candidate-host measurements, physical-host IP tests,
contact fixtures and encoding comparison are independently eligible. After G01,
location, stationary inputs, power, antenna, environmental and BLE studies are
eligible; perform them sequentially as capacity permits. Optional speech (17)
may move later and does not block standalone Drive. After G05, expansion tracks
are independently optional; G06a–G06d represent independent decisions, not one coupled
launch of all expansion products.

Keep IDs stable, update status/evidence and prerequisites together, and renumber
stages in both chart and register when order changes. Preserve historical dates.
On a failed gate, record HOLD or REVISE and update the relevant ADR/requirements
before replanning downstream investment. A01 means a local commit, not a push/PR.
External reviews, equipment procurement and physical test arrangements are
unassigned and must be arranged; this document does not authorise spending,
external outreach, RF transmission or public-road trials.

## Historical and reviewed follow-up milestones

Concept entries record exploration, not hardware completion. All foundation
commits on 4 October remain point milestones: no development duration is inferred.
Follow-up milestones retain their original evidence dates; their A01 commit hashes
are recorded in the register. Committing preparation does not close a product gate.

```mermaid
gantt
    title Recorded milestones — actual dates
    dateFormat YYYY-MM-DD
    axisFormat %Y-%m
    todayMarker off
    section History
    H01 Initial vehicle network and dashboard reporting concept :done, milestone, H01, 2025-02-25, 0d
    H02 Consider geographically relevant road alerts :done, milestone, H02, 2025-02-25, 0d
    H03 Begin LoRa and ESP32 implementation exploration :done, milestone, H03, 2025-04-07, 0d
    H04 Outline open-source retrofit devices and event confirmation :done, milestone, H04, 2025-04-07, 0d
    H05 Investigate TTGO T-Beam hardware suitability :done, milestone, H05, 2025-04-07, 0d
    H06 Revisit the LoRa and Meshtastic car-device concept :done, milestone, H06, 2026-05-17, 0d
    H07 Explore Haven and Wi-Fi HaLow relevance :done, milestone, H07, 2026-05-18, 0d
    H08 Explore Reticulum as the common networking layer :done, milestone, H08, 2026-10-04, 0d
    H09 Introduce Wawet ecosystem and Drive product direction :done, milestone, H09, 2026-10-04, 0d
    H10 chore(licensing) - establish open-source licence scopes :done, milestone, H10, 2026-10-04, 0d
    H11 feat(simulator) - add versioned road events and vehicle demo :done, milestone, H11, 2026-10-04, 0d
    H12 feat(network) - add isolated Reticulum delivery spike :done, milestone, H12, 2026-10-04, 0d
    H13 docs(architecture) - document research and security boundaries :done, milestone, H13, 2026-10-04, 0d
    H14 docs(devices) - define product requirements and hardware concepts :done, milestone, H14, 2026-10-04, 0d
    H15 docs(community) - add contribution policies and initial backlog :done, milestone, H15, 2026-10-04, 0d
    H16 ci - add foundation checks and dependency updates :done, milestone, H16, 2026-10-04, 0d
    H17 docs - add project entry points and agent handoff :done, milestone, H17, 2026-10-04, 0d
    H18 chore(deps) - bump actions/checkout from 4 to 7 (1) :done, milestone, H18, 2026-10-04, 0d
    H19 chore(deps-dev) - bump mypy from 1.18.2 to 2.3.1 (3) :done, milestone, H19, 2026-10-04, 0d
    H20 chore(deps-dev) - update setuptools requirement from <81,>=77 to >=77,<85 (5) :done, milestone, H20, 2026-10-04, 0d
    H21 chore(deps-dev) - bump ruff from 0.13.3 to 0.16.9 (4) :done, milestone, H21, 2026-10-04, 0d
    H22 chore(deps) - bump actions/setup-python from 5 to 7 (2) :done, milestone, H22, 2026-10-04, 0d
    section Reviewed follow-up
    L01 Feasibility review pack :done, milestone, L01, 2026-10-04, 0d
    L02 Signed SINGLE experiment :done, milestone, L02, 2026-10-04, 0d
    L03 Contact campaign harness :done, milestone, L03, 2026-10-04, 0d
    L04 Queue and campaign regression tests :done, milestone, L04, 2026-10-04, 0d
    L05 Archived local campaign evidence :done, milestone, L05, 2026-10-04, 0d
```

## Work sequence

```mermaid
gantt
    title Work sequence — numbered stages, not time
    dateFormat YYYY-MM-DD
    axisFormat S%j
    todayMarker off
    section Feasibility
    A01 Review, check and commit local research :done, A01, 1970-01-01, 1d
    A02 Agree feasibility thresholds and host role :done, A02, 1970-01-02, 1d
    01 Exact-version distribution review :done, 01, 1970-01-03, 11d
    04 Measure standalone host options :04, 1970-01-04, 1d
    03 Physical-host authenticated contact campaign :03, 1970-01-05, 1d
    05 UK profile and conformity review :05, 1970-01-06, 9d
    07 Deterministic contact scenarios :done, 07, 1970-01-07, 1d
    09 Compare event encodings :done, 09, 1970-01-08, 1d
    18 Verify prior-art claims :done, 18, 1970-01-09, 1d
    14 Authenticated event and abuse design :14, 1970-01-10, 1d
    15 Privacy and retention review :15, 1970-01-11, 1d
    02 Select two regional RNode units :02, 1970-01-15, 1d
    08 Radio airtime and burst experiment :08, 1970-01-16, 1d
    G01 GO / HOLD / REVISE — feasibility :milestone, G01, 1970-01-17, 0d
    section Drive prototype
    06 GNSS versus phone location :06, 1970-01-18, 1d
    10 Stationary tactile taxonomy study :10, 1970-01-19, 1d
    11 Automotive USB power boundary :11, 1970-01-20, 1d
    12 Antenna placement and mounting :12, 1970-01-21, 1d
    13 Thermal and vibration requirements :13, 1970-01-22, 1d
    16 BLE control, pairing and bench proof :16, 1970-01-23, 1d
    17 Offline phone speech matrix :17, 1970-01-24, 1d
    A03 Production transport adapter :A03, 1970-01-25, 1d
    A04 Standalone Drive integration :A04, 1970-01-26, 1d
    A05 Prototype validation and safety review :A05, 1970-01-27, 1d
    G02 GO / HOLD / REVISE — prototype :milestone, G02, 1970-01-28, 0d
    section Custom electronics
    A06 PCB, RF layout and test access :A06, 1970-01-29, 1d
    A07 Enclosure and modular mounts :A07, 1970-01-30, 1d
    A08 Custom hardware verification :A08, 1970-01-31, 1d
    G03 GO / HOLD / REVISE — electronics :milestone, G03, 1970-02-01, 0d
    section Network pilot
    20 Relay versus Gateway minimum roles :20, 1970-02-02, 1d
    A09 Minimal Relay/Gateway implementation :A09, 1970-02-03, 1d
    A10 Opt-in mobile pilot prototype :A10, 1970-02-04, 1d
    A11 Consent, security and trial readiness :A11, 1970-02-05, 1d
    A12 Controlled network pilot :A12, 1970-02-06, 1d
    G04 GO / HOLD / REVISE — pilot :milestone, G04, 1970-02-07, 0d
    section Productisation
    A13 Recoverable signed updates and service :A13, 1970-02-08, 1d
    A14 DFM, suppliers and manufacturing QA :A14, 1970-02-09, 1d
    A15 Whole-product conformity and release rights :A15, 1970-02-10, 1d
    A16 Packaging, onboarding and support economics :A16, 1970-02-11, 1d
    A17 Brand clearance and public claims review :A17, 1970-02-12, 1d
    G05 GO / HOLD / REVISE — small batch :milestone, G05, 1970-02-13, 0d
    A18 Small batch and support feedback :A18, 1970-02-14, 1d
    section Ecosystem
    19 UK HaLow infrastructure experiment :19, 1970-02-15, 1d
    A19 Pocket application feasibility :A19, 1970-02-16, 1d
    A20 Optional home/community integrations :A20, 1970-02-17, 1d
    A21 Evidence-led fleet features :A21, 1970-02-18, 1d
    G06a GO / HOLD / REVISE — HaLow :milestone, G06a, 1970-02-19, 0d
    G06b GO / HOLD / REVISE — Pocket :milestone, G06b, 1970-02-20, 0d
    G06c GO / HOLD / REVISE — integrations :milestone, G06c, 1970-02-21, 0d
    G06d GO / HOLD / REVISE — fleet :milestone, G06d, 1970-02-22, 0d
```

## Task register

### History

| ID / task | Status / position | Prerequisites | Completion criterion | Evidence / remaining blockers |
| --- | --- | --- | --- | --- |
| **H01** Initial vehicle network and dashboard reporting concept | Committed; 2025-02-25 / `8d5c231` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../docs/concept.md). None for this recorded milestone. |
| **H02** Consider geographically relevant road alerts | Committed; 2025-02-25 / `5dd7728` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../docs/concept.md). None for this recorded milestone. |
| **H03** Begin LoRa and ESP32 implementation exploration | Committed; 2025-04-07 / `afed731` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../docs/concept.md). None for this recorded milestone. |
| **H04** Outline open-source retrofit devices and event confirmation | Committed; 2025-04-07 / `e570670` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../docs/concept.md). None for this recorded milestone. |
| **H05** Investigate TTGO T-Beam hardware suitability | Committed; 2025-04-07 / `51a993b` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../docs/concept.md). None for this recorded milestone. |
| **H06** Revisit the LoRa and Meshtastic car-device concept | Committed; 2026-05-17 / `06f4179` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../docs/concept.md). None for this recorded milestone. |
| **H07** Explore Haven and Wi-Fi HaLow relevance | Committed; 2026-05-18 / `6d3b8df` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../docs/concept.md). None for this recorded milestone. |
| **H08** Explore Reticulum as the common networking layer | Committed; 2026-10-04 / `cb3cc5c` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../docs/concept.md). None for this recorded milestone. |
| **H09** Introduce Wawet ecosystem and Drive product direction | Committed; 2026-10-04 / `1323fc6` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../docs/concept.md). None for this recorded milestone. |
| **H10** chore(licensing): establish open-source licence scopes | Committed; 2026-10-04 / `5190f6b` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../LICENSING.md). None for this recorded milestone. |
| **H11** feat(simulator): add versioned road events and vehicle demo | Committed; 2026-10-04 / `cd0eed4` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../protocol/road-event-v1.md). None for this recorded milestone. |
| **H12** feat(network): add isolated Reticulum delivery spike | Committed; 2026-10-04 / `0a940bb` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../docs/research/reticulum-spike.md). None for this recorded milestone. |
| **H13** docs(architecture): document research and security boundaries | Committed; 2026-10-04 / `b22f058` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../docs/architecture/system.md). None for this recorded milestone. |
| **H14** docs(devices): define product requirements and hardware concepts | Committed; 2026-10-04 / `84a1136` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../devices/drive/docs/product-requirements.md). None for this recorded milestone. |
| **H15** docs(community): add contribution policies and initial backlog | Committed; 2026-10-04 / `35b31b3` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../docs/community/backlog.md). None for this recorded milestone. |
| **H16** ci: add foundation checks and dependency updates | Committed; 2026-10-04 / `548d214` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../.github/workflows/checks.yml). None for this recorded milestone. |
| **H17** docs: add project entry points and agent handoff | Committed; 2026-10-04 / `6a500e5` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../docs/agent-handoff.md). None for this recorded milestone. |
| **H18** chore(deps): bump actions/checkout from 4 to 7 (#1) | Committed; 2026-10-04 / `cb4a894` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../.github/workflows/checks.yml). None for this recorded milestone. |
| **H19** chore(deps-dev): bump mypy from 1.18.2 to 2.3.1 (#3) | Committed; 2026-10-04 / `ae0535c` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../pyproject.toml). None for this recorded milestone. |
| **H20** chore(deps-dev): update setuptools requirement from <81,>=77 to >=77,<85 (#5) | Committed; 2026-10-04 / `b18926a` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../pyproject.toml). None for this recorded milestone. |
| **H21** chore(deps-dev): bump ruff from 0.13.3 to 0.16.9 (#4) | Committed; 2026-10-04 / `f19b6dd` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../pyproject.toml). None for this recorded milestone. |
| **H22** chore(deps): bump actions/setup-python from 5 to 7 (#2) | Committed; 2026-10-04 / `29bccc6` | None | Historical concept, implementation or maintenance milestone recorded in Git; not proof of product feasibility. | [Evidence / specification](../.github/workflows/checks.yml). None for this recorded milestone. |

### Reviewed follow-up

| ID / task | Status / position | Prerequisites | Completion criterion | Evidence / remaining blockers |
| --- | --- | --- | --- | --- |
| **L01** Feasibility review pack | Committed; 2026-10-04 / `e42ae0e` | None | Review briefs, dependency inventory and HOLD decision recorded. | [Evidence / specification](../docs/research/feasibility-gates.md). Qualified reviews, quotes and physical measurements remain pending. |
| **L02** Signed SINGLE experiment | Committed; 2026-10-04 / `ae4ba6e` | None | Local authenticated delivery, churn and bounded absent-discovery experiment recorded. | [Evidence / specification](../tools/rns_authenticated_spike.py). Two physical hosts and deployment key lifecycle remain unproven. |
| **L03** Contact campaign harness | Committed; 2026-10-04 / `e42ae0e` | None | Repeatable controlled contact windows, socket reconnect, bounded overload and offline analysis implemented. | [Evidence / specification](../tools/rns_contact_campaign.py). Physical-host execution remains pending; product thresholds agreed in A02. |
| **L04** Queue and campaign regression tests | Committed; 2026-10-04 / `ae4ba6e`, `e42ae0e` | None | Regression coverage and historical 45-test contributor check recorded; queue regression is in tests/test_spike_queue.py. | [Evidence / specification](../tests/test_contact_campaign.py). A01 review/check passed; hosted Python 3.12/3.13 results not established. |
| **L05** Archived local campaign evidence | Committed; 2026-10-04 / `e42ae0e` | None | 490 full trials and 26 final-source smoke trials recorded with exact-source/raw archives. | [Evidence / specification](../docs/research/contact-campaign-results.md). Single-host controlled IP observations; no radio or clock-certified cross-host latency. |

### Feasibility

| ID / task | Status / position | Prerequisites | Completion criterion | Evidence / remaining blockers |
| --- | --- | --- | --- | --- |
| **A01** Review, check and commit local research | Complete; S001 / this documentation commit | L01, L02, L03, L04, L05 | Review all modified/untracked research and source, rerun relevant checks, separate historical/new evidence and commit reviewed work; no push implied. | [Evidence / specification](../docs/validation.md). Reviewed source/evidence committed at `ae4ba6e` and `e42ae0e`; new validation is recorded separately. No push. |
| **A02** Agree feasibility thresholds and host role | Committed; 2026-10-04 / `b46261b`; S002 | A01 | Record numeric latency/loss, contact-window, startup, memory, power and delivered-cost limits; clarify application host versus modem and stop/revise criteria. | [Evidence / specification](../docs/research/feasibility-gates.md). [T01–T09 and host boundary agreed](research/feasibility-thresholds.md) on 4 October 2026. Physical-host access remains outstanding. |
| **01** Exact-version distribution review | Complete locally; 2026-10-04; S003–S013 | A02 | Document maintainer self-review of exact releases where selected, rights/restrictions/notices, unresolved risks and a dated form-specific release decision; no external legal review required for task 01. | [Evidence / specification](../LICENSING.md). [Adopted decision and residual risks](research/distribution-decision.md); bounded scope complete, upstream redistribution/bundles unapproved. External review optional. LXMF unselected. |
| **04** Measure standalone host options | Closed (done); S004 | A02 | Run parser/queue and networking workload on actual candidate hosts; archive runtime, memory, measured current, startup/recovery and total quoted cost; retain standalone usefulness. | [Evidence / specification](../docs/research/feasibility-gates.md). [Bench preparation](research/standalone-host-bench.md) complete: Zero 2 W first-screen recommendation and measurement/equipment checklist. Workload driver implemented and locally validated; hardware, calibrated instruments, measurements and quotes absent. Closed 18 Dec 2026 under G01 = REVISE: standalone Linux host dropped; MCU consolidation demonstrated by the Heltec V4.3 spike - see [MCU-consolidation feasibility](research/mcu-consolidation-feasibility.md); USB power (T07/T08) deferred, tracked separately. |
| **03** Physical-host authenticated contact campaign | Closed (MVP-complete); S005 | A02, L02, L03, L04, L05 | All three owned Heltec WiFi LoRa 32 V4.3 boards online over LoRa + muReticulum (the MCU-consolidation product architecture); raw discovery/latency/loss/overhead, clock uncertainty, contact windows, timeout and stale-queue/recovery evidence against thresholds. | [Evidence / specification](../docs/research/contact-campaign.md). Availability/validated-acceptance/contact timing and offline T01–T03 screening implemented; only local/synthetic evidence exists. Rescoped 18 Dec 2026 under G01 = REVISE: campaign moves from two isolated Linux hosts over TCP/RNS to a three-node Heltec LoRa mesh, extending the spike's symmetric LoRa exchange. RF trial authorised by the maintainer (18 Dec 2026) and the third Heltec board is connected. Campaign executed 18 Dec 2026 on all three boards: mesh discovery + LXMF delivery demonstrated (run 2 delivered 6/6 messages); one intermittent simultaneous-send collision observed (7288/7cf0) and logged as a task-08 design input (send-stagger/TDMA). Card closed as MVP-complete 18 Dec 2026 (MVP-first direction); remaining measured contact windows + latency/loss/overhead against agreed thresholds deferred to the Post-MVP certification/lab/measurement card. |
| **05** UK profile and conformity review | Closed (MVP-complete); S006–S014 | A02, 04 | Complete exact applicable IR2030 rows, access/power/antenna limits, standard editions, classification and written qualified lab assessment of the proposed test setup - for the integrated Heltec WiFi LoRa 32 V4.3 unit (MCU + LoRa on one board), including verifying the supplied antenna gain at 868 MHz (moved from task 02). | [Evidence / specification](../docs/research/uk-regulatory.md). No approved radio profile or RF test setup. Rescoped 18 Dec 2026 under G01 = REVISE to the integrated Heltec V4 unit; 10 dBm conducted ceiling and 2 dBi antenna limits still apply; posture settled (maintainer, 18 Dec 2026): ultimately a commercial product if viable, so a qualified conformity assessment will eventually be required; but lab spend is deferred until a viable product and commercial success are confirmed, so the qualified-lab-assessment item is deprioritised/deferred (not cancelled). The zero-cost desk work continues and gates the authorised RF trial: the IR2030 regional profile plus the 868 MHz antenna-gain measurement (stays a measurement task; the 2.39 dBi figure is US-band only). External review may run while stages 7–14 proceed. Draft UK radio profile created 18 Dec 2026 ([uk-radio-profile.md](../docs/research/uk-radio-profile.md)): binds GB non-specific SRD to IR2030/1/16 (868.3 MHz, 125 kHz, 25 mW e.r.p.), EN 300 220-2 V3.3.1 designation (notice 0130/26), project ceilings 10 dBm conducted / ≤2 dBi antenna; antenna gain confirmed unverified at desk (reseller ~2.6 dBi EU868 exceeds the 2 dBi cap; 2.39 dBi is US-band; no verified 868 MHz figure), so the 868 MHz measurement blocks finalisation (stays a measurement task). Qualified-lab assessment + maintainer sign-off pending. Card closed as MVP-complete 18 Dec 2026 (MVP-first direction); the qualified-lab assessment + 868 MHz antenna-gain measurement deferred to the Post-MVP certification/lab/measurement card. |
| **07** Deterministic contact scenarios | Committed; 2026-10-04 / `c0dd25b`; S007 | A02 | Passing, convoy, rural and dense fixtures with delivery/expiry metrics and no claims of field performance. | [Runbook and results](research/contact-scenarios.md). Four fixtures, 53-test contributor check and repeatable JSON; simulation only. |
| **09** Compare event encodings | Committed; 2026-10-04 / `3e247c8`; S008 | A02 | Measure bytes and parser footprint with bounded optional fields/signatures; preserve frozen v1 vectors and document comparisons. | [Comparison and results](research/encoding-comparison.md). Bounded desktop comparison complete; MCU/whole-host memory acceptance remains task 04; v1 unchanged. |
| **18** Verify prior-art claims | Committed; 2026-10-04 / `2f21ac5`; S009 | A01 | Locate repositories/licences and independent reproducible evidence; label unverified claims; import no unreviewed code. | [Review and evidence](research/prior-art.md). Eight-system desk review and pinned Waycast unit tests complete; GUI/physical/independent chronology remain unverified; no code imported. |
| **14** Authenticated event and abuse design | Closed (MVP-complete); S010 | 03, 09 | Specify signature/domain separation, key lifecycle and payload budget; test replay/flood/Sybil/corroboration limits; update protocol/ADR if behaviour changes. | [Evidence / specification](../docs/security/threat-model.md). v2 authenticated envelope design, specification (ADR 0009, road-event-v2) and experimental implementation committed 11 December 2026 (`6cb3e8c`, `d77e4e6`, `41b254f`, `07f9807`); replay/flood/Sybil/key-lifecycle regression tests present in tests/test_security.py; v1 vectors unchanged (v1 spec carries a cross-link only). Maintainer acceptance recorded 17 Dec 2026; card closed as MVP-complete 18 Dec 2026 (MVP-first direction), remaining physical-host task 03 validation evidence deferred to the Post-MVP certification/lab/measurement card; pinned local signatures are not a public trust system. |
| **15** Privacy and retention review | Closed (MVP-complete); S011 | 14 | Review wire/link correlation, define actual erasure schedule, consent and participant-data handling; record threat-review findings. | [Evidence / specification](../docs/security/privacy.md). Design review committed 11 December 2026 (`39be0e1`, `b289f29`); covers wire/link correlation (findings P1/P2), the on-access erasure schedule cited to tested code (P3), third-party-copy limits (P4), consent and participant-data handling, with threat-model cross-references. Maintainer acceptance recorded 17 Dec 2026; card closed as MVP-complete 18 Dec 2026 (MVP-first direction), required data-protection assessment deferred to the Post-MVP certification/lab/measurement card (prerequisite 14 physical-host evidence also deferred). |
| **02** Select two regional RNode units | Closed (done); S015 | 04, 05 | Confirm the Heltec WiFi LoRa 32 V4.3 (HTIT-WB32LAF, ESP32-S3 + SX1262) as the production radio unit for MCU consolidation - no new hardware procurement; the two owned V4.3 boards (plus one spare) are the units. | [Evidence / specification](../docs/research/feasibility-gates.md). Closed 18 Dec 2026 under G01 = REVISE: no procurement (owned hardware); RNode-firmware/rnodeconf mapping moot under MCU consolidation; 868 MHz antenna-gain verification moved to task 05. |
| **08** Radio airtime and burst experiment | Deferred post-MVP; S016 | 02, 03, 05, 07, 14 | On the approved RF setup, measure complete frames/control/retry traffic, legal airtime budget, simultaneous senders and freshness within contact deadlines - for the integrated Heltec WiFi LoRa 32 V4.3 unit (MCU + LoRa + muReticulum). | [Evidence / specification](../docs/community/backlog.md). Rescoped 18 Dec 2026 under G01 = REVISE to the integrated Heltec V4 unit; picks up the LoRa airtime/duty-cycle measurement deferred when task 04 closed. Requires physical radios and reviewed RF setup (task 05). RF trial authorised by the maintainer (18 Dec 2026), so transmission is authorised for the campaign/airtime work. Campaign finding (18 Dec 2026): simultaneous transmitters in the half-duplex LoRa mesh collide intermittently (one node's TX blocks the other's RX); evaluate send-stagger/TDMA scheduling as part of the simultaneous-sender/airtime measurements. Card marked complete-as-deferred 18 Dec 2026 (MVP-first direction, maintainer choice): measurement scope deferred to the Post-MVP certification/lab/measurement Trello card; the airtime/burst/duty-cycle experiment continues post-MVP (feeds network-pilot task 20 + gate 05 duty-cycle compliance); RF trial remains authorised. |
| **G01** GO / HOLD / REVISE — feasibility | Closed (GO); S017 | 01, 02, 03, 04, 05, 08 | Record evidence-backed closure of gates 01–05 and acceptable host/contact/airtime/cost results; otherwise hold or revise architecture/product and replan. | [Evidence / specification](../docs/research/feasibility-gates.md). Current decision is GO (maintainer, 18 Dec 2026): proceed to the MVP / Drive-prototype build phase - feasibility demonstrated on the MCU-consolidation architecture (no separate Linux SBC; Heltec V4-class board running the Wawet app + LoRa) by the three-node Heltec LoRa campaign (6/6 delivered in run 2). Scope: certification/lab/measurement evidence deferred post-MVP (cards 03/05/14/15 closed MVP-complete; gates 03/05 open pending it); bundled-image approval still withheld. History: REVISE (maintainer, 18 Dec 2026) pivoted to MCU consolidation + rescoped cards 02/03/04/05/08; Reticulum/muReticulum stays proof-of-concept, not necessarily the long-term stack; USB power (T07/T08) deferred, not a blocker. |

### Drive prototype

| ID / task | Status / position | Prerequisites | Completion criterion | Evidence / remaining blockers |
| --- | --- | --- | --- | --- |
| **06** GNSS versus phone location | Open; S018 | G01 | Measure cold/warm starts, no-phone operation, bad-sky/stale fixes, locked-phone permissions/BLE and cost; select valid location/time policy. | [Evidence / specification](../devices/drive/docs/product-requirements.md). Location/time policy decided 19 Dec 2026: onboard GNSS supplies time and location (ADR 0012); the maintainer ordered a Lobamop L76K four-pack 19 Dec 2026 (fitted to the boards' dedicated GNSS ports 21 Dec), superseding the earlier no-spend hold. The dependency-free NMEA receive core (`wawet_gps.py`) and receive-only bench spike are pre-built, host-tested (39 tests) and dry-run on Wawet-7288 (93e3171/94e9d67). Measurement not started; the modules are fitted but first-hardware reception is unproven (the spike captured 0 sentences; diagnostics under way). Bench/MVP demos with fixed test positions via the NoLocation seam (D03 withholding). |
| **10** Stationary tactile taxonomy study | Open; S019 | G01 | Compare three/four-input stationary mockups; measure touch differentiation, mistakes, feedback, accidental activation and undo. | [Evidence / specification](../devices/drive/docs/human-factors.md). Not started; requires listed predecessors. |
| **11** Automotive USB power boundary | Open; S020 | G01, 04 | Compare adapters/cables; measure ignition/brownout, abrupt loss/restart and parked standby; choose protected power boundary. | [Evidence / specification](../devices/drive/docs/product-requirements.md). Not started; requires listed predecessors. |
| **12** Antenna placement and mounting | Open; S021 | G01, 02, 05 | Measure supplied-antenna RF in representative vehicles and assess safe placement, strain relief and removal on approved setup. | [Evidence / specification](../devices/drive/docs/hardware-concepts.md). Not started; requires listed predecessors. |
| **13** Thermal and vibration requirements | Open; S022 | G01 | Measure environments, choose component/enclosure limits, UV/adhesive requirements and qualified lab plan; avoid invented ratings. | [Evidence / specification](../devices/drive/docs/product-requirements.md). Not started; requires listed predecessors. |
| **16** BLE control, pairing and bench proof | Open; S023 | G01, 14, 15 | Define command/result bodies and authenticated no-display ownership flow; test bounded MTU/replay, denial/disconnect and no-phone independence on bench. | [Evidence / specification](../devices/drive/docs/ble-gatt.md). Not started; requires listed predecessors. |
| **17** Offline phone speech matrix | Open; S024 | 16, 15 | Measure Android/iOS device/language offline support, permission handling, latency and failure without upload. | [Evidence / specification](../docs/research/phone-speech.md). Optional phone feature; may be deferred without blocking standalone Drive. |
| **A03** Production transport adapter | Closed (software-complete); S025 | G01, 14, 15 | Implement only justified RNS integration; serialise callbacks to application thread, bound queues, preserve expiry on retries, test key/lifecycle/shutdown/recovery. | [Evidence / specification](../docs/architecture/system.md). Closed software-complete 18 Dec 2026 (standing MVP-first completion goal): added wawet.rns_adapter, an EventTransport over one injected PacketBackend seam (Reticulum never imported; the seam is the single justified RNS integration point, ADR 0010), with callbacks marshalled onto one dispatcher thread through a bounded inbox, bounded retry queues that re-send byte-identical frames (preserving creation time and expiry), idempotent bounded close, and 16 tests covering marshalling/bounds/retry-expiry/key-lifecycle/shutdown/recovery plus Vehicle end-to-end (full gate 117 tests, ruff + mypy strict clean, dependencies still empty). Bearer wiring and on-air measurement remain: A04 integrates the selected host/radio on hardware. Commits 09b4607 (code+tests), 7604280 (ADR 0010), 5f64d84 (system.md). |
| **A04** Standalone Drive integration | Open; S026 | A03, 06, 10, 11, 12, 13, 16 | Integrate selected host/radio, valid GNSS/time, tactile inputs, power, supplied antenna and BLE; demonstrate useful phone/cloud-free operation and stale-fix withholding. | [Evidence / specification](../devices/drive/docs/product-requirements.md). Groundwork complete: hardware-validated MicroPython protocol/auth port (7c7bed0) and a custom LoRa bearer bench-validated 6/6 across three Heltecs (ADR 0011, 88661be), pushed 19 Dec 2026. A Drive app core scaffold (wawet_app.py) is now built and on-device-validated (12/12 on Wawet-7288; commits 7ece972/0af1faa/e70bc91/10b7aa2 pushed, post-review hardening + on-device evidence committed on top), and the dependency-free NMEA receive core (wawet_gps.py) plus receive-only bench spike are pre-built and dry-run on Wawet-7288 (93e3171/94e9d67); the ordered L76K four-pack arrived and was fitted to the boards' GNSS ports 21 Dec 2026 (first-hardware reception under diagnostics). Full integration (GNSS, tactile UI, power, BLE pairing) still requires listed predecessors. |
| **A05** Prototype validation and safety review | Open; S027 | A04, 14, 15 | Pass stationary UX, vectors/flood/expiry, location/time fault, power recovery, mounting and diagnostic privacy tests; approve controlled vehicle plan before moving tests. | [Evidence / specification](../devices/drive/docs/human-factors.md). Not started; requires listed predecessors. |
| **G02** GO / HOLD / REVISE — prototype | Gate; S028 | A05 | Record standalone operation and safe stationary UX evidence, cost and controlled-test readiness; resolve critical findings before custom electronics. | [Evidence / specification](../docs/roadmap.md). Not started; requires listed predecessors. |

### Custom electronics

| ID / task | Status / position | Prerequisites | Completion criterion | Evidence / remaining blockers |
| --- | --- | --- | --- | --- |
| **A06** PCB, RF layout and test access | Open; S029 | G02 | Create original schematics/PCB, RF layout, protected power, debug/recovery and manufacturing pads; review licence/source scope and costed BOM. | [Evidence / specification](../devices/drive/docs/product-requirements.md). Not started; requires listed predecessors. |
| **A07** Enclosure and modular mounts | Open; S030 | A06, 12, 13 | Design enclosure/mount/cable system with serviceability, measured thermal/UV/vibration and safe vehicle placement requirements. | [Evidence / specification](../devices/drive/docs/hardware-concepts.md). Not started; requires listed predecessors. |
| **A08** Custom hardware verification | Open; S031 | A06, A07, 05 | Run electrical, RF, environmental and recovery tests; capture failures/revisions and current BOM/assembly/yield estimates. | [Evidence / specification](../docs/roadmap.md). Not started; requires listed predecessors. |
| **G03** GO / HOLD / REVISE — electronics | Gate; S032 | A08 | Prototype passes agreed electrical/RF/environmental limits with viable costed BOM; approve pilot investment or revise. | [Evidence / specification](../docs/roadmap.md). Not started; requires listed predecessors. |

### Network pilot

| ID / task | Status / position | Prerequisites | Completion criterion | Evidence / remaining blockers |
| --- | --- | --- | --- | --- |
| **20** Relay versus Gateway minimum roles | Open; S033 | G03, A03, 08 | Prove forwarding responsibilities and propagation separately from modem; measure power, airtime and total cost. | [Evidence / specification](../devices/gateway/README.md). Not started; requires listed predecessors. |
| **A09** Minimal Relay/Gateway implementation | Open; S034 | 20 | Implement justified forwarding/service roles using RNS; bounded freshness, opt-in diagnostics and low-cardinality metrics without raw locations. | [Evidence / specification](../docs/architecture/system.md). Not started; requires listed predecessors. |
| **A10** Opt-in mobile pilot prototype | Open; S035 | G03, 16, 15 | Provide minimal pairing/maps/report interface for pilot, with explicit permissions and phone-absent baseline; speech included only if task 17 passes. | [Evidence / specification](../devices/drive/docs/feature-matrix.md). Not started; requires listed predecessors. |
| **A11** Consent, security and trial readiness | Open; S036 | A09, A10, A05, 14, 15 | Revalidate authenticated reports, abuse/privacy and erasure; define participants, safe sites, consent, approved radio/driver plan and stop criteria. | [Evidence / specification](../docs/security/privacy.md). Not started; requires listed predecessors. |
| **A12** Controlled network pilot | Open; S037 | A11 | Collect consented multi-device/vehicle coverage, freshness, density/usefulness, failure and support evidence under reviewed controlled-test plan. | [Evidence / specification](../docs/roadmap.md). No public road trial before radio and driver safety review; no real participant locations committed. |
| **G04** GO / HOLD / REVISE — pilot | Gate; S038 | A12 | Demonstrate useful authenticated coverage/freshness, manageable privacy/abuse/support burden and willingness to pay; revise if participation economics fail. | [Evidence / specification](../docs/business/open-source-commercial-model.md). Not started; requires listed predecessors. |

### Productisation

| ID / task | Status / position | Prerequisites | Completion criterion | Evidence / remaining blockers |
| --- | --- | --- | --- | --- |
| **A13** Recoverable signed updates and service | Open; S039 | G04, 14 | Implement signed update, interrupted-update recovery/rollback, ownership transfer, debug/service access and documented support lifetime. | [Evidence / specification](../devices/drive/docs/product-requirements.md). Not started; requires listed predecessors. |
| **A14** DFM, suppliers and manufacturing QA | Open; S040 | G04, A08 | Freeze costed BOM/alternatives, supplier quotes, DFM, functional/RF fixtures, serial/revision traceability, yield and supply continuity. | [Evidence / specification](../devices/drive/docs/product-requirements.md). Not started; requires listed predecessors. |
| **A15** Whole-product conformity and release rights | Open; S041 | A13, A14, 01, 05 | Obtain applicable final-product radio/EMC/safety/environmental conformity evidence, technical file/declarations/markings and exact release dependency/source obligations. | [Evidence / specification](../LICENSING.md). Qualified conformity and distribution review required; module listing is insufficient. |
| **A16** Packaging, onboarding and support economics | Open; S042 | A14 | Validate supplied accessories, accessible instructions/onboarding, teardown/service, warranty/returns, delivered/channel costs and support burden. | [Evidence / specification](../docs/business/open-source-commercial-model.md). Not started; requires listed predecessors. |
| **A17** Brand clearance and public claims review | Open; S043 | G04 | Resolve working-name/trademark clearance and verify price, range, privacy/safety and availability claims against evidence. | [Evidence / specification](../docs/business/trademark-policy.md). Not started; requires listed predecessors. |
| **G05** GO / HOLD / REVISE — small batch | Gate; S044 | A13, A14, A15, A16, A17 | Approve compliant manufacturable release, viable unit economics, recovery/support/warranty and traceability; then authorise a limited batch separately. | [Evidence / specification](../docs/roadmap.md). Not started; requires listed predecessors. |
| **A18** Small batch and support feedback | Open; S045 | G05 | Produce authorised limited batch, record QA/yield/returns/support and correct defects before wider scale. | [Evidence / specification](../docs/roadmap.md). Not started; requires listed predecessors. |

### Ecosystem

| ID / task | Status / position | Prerequisites | Completion criterion | Evidence / remaining blockers |
| --- | --- | --- | --- | --- |
| **19** UK HaLow infrastructure experiment | Conditional; S046 | A18, 20 | Obtain regional module quotes, review driver/firmware rights and approved legal profile; measure IP goodput/current. | [Evidence / specification](../docs/research/halow.md). Not started; requires listed predecessors. |
| **A19** Pocket application feasibility | Conditional; S047 | A18 | Define standalone Pocket use cases; measure battery/power, privacy, usefulness and applicable radio feasibility before product commitment. | [Evidence / specification](../devices/pocket/README.md). Not started; requires listed predecessors. |
| **A20** Optional home/community integrations | Conditional; S048 | A18, A09 | Validate opt-in MQTT/Home Assistant/community uses with clear gateway roles, privacy, power and usefulness gates. | [Evidence / specification](../docs/architecture/system.md). Not started; requires listed predecessors. |
| **A21** Evidence-led fleet features | Conditional; S049 | A18 | Validate fleet demand, install/support economics and privacy without mandatory basic-use subscription or accounts. | [Evidence / specification](../docs/business/open-source-commercial-model.md). Not started; requires listed predecessors. |
| **G06a** GO / HOLD / REVISE — HaLow | Gate; S050 | 19 | Review this track against measured goodput/current, UK profile, dependency rights and infrastructure usefulness; proceed independently or defer. | [Evidence / specification](../docs/research/halow.md). Not started; requires listed predecessors. |
| **G06b** GO / HOLD / REVISE — Pocket | Gate; S051 | A19 | Review Pocket use cases, battery/power, privacy, radio feasibility and usefulness; proceed independently or defer. | [Evidence / specification](../devices/pocket/README.md). Not started; requires listed predecessors. |
| **G06c** GO / HOLD / REVISE — integrations | Gate; S052 | A20 | Review each integration for opt-in privacy, gateway power, regulatory scope and demonstrated usefulness; proceed independently or defer. | [Evidence / specification](../docs/architecture/system.md). Not started; requires listed predecessors. |
| **G06d** GO / HOLD / REVISE — fleet | Gate; S053 | A21 | Review fleet demand, privacy and measured installation/support economics; preserve standalone basic use and proceed independently or defer. | [Evidence / specification](../docs/business/open-source-commercial-model.md). Not started; requires listed predecessors. |

### Deferred

| ID / task | Status / position | Prerequisites | Completion criterion | Evidence / remaining blockers |
| --- | --- | --- | --- | --- |
| **D01** Sensor applications | Deferred; Unscheduled | None | Define separate use case and its own power/privacy/regulatory/usefulness gates before scheduling. | [Evidence / specification](../docs/vision.md). Future scope; no promised prototype. |
| **D02** Optional long-distance research | Deferred; Unscheduled | None | Justify a separate research objective and regional legal/licensing constraints before scheduling. | [Evidence / specification](../docs/research/amateur-radio.md). Optional future research; no approved consumer carriage. |

## Reconciliation and validation

All [20 backlog IDs](community/backlog.md) are retained. [Roadmap](roadmap.md)
phase 0 is the committed history/local follow-up; phase 1 is the feasibility
sequence plus production transport and BLE bench proof; phase 2 is standalone
Drive integration and prototype validation; phases 3–6 are custom electronics,
pilot, productisation and conditional expansion respectively. Task scheduling
crosses the broad roadmap labels where integration needs it; no phase gate is
bypassed. G01 is the added explicit investment decision for gates 01–05.

A01 reviewed all originally modified/untracked research and source. `ae4ba6e`
commits the signed spike, queue test and initial raw/inventory records; `e42ae0e`
commits campaign tooling/tests, feasibility briefs, historical archives and new
A01 revalidation. This documentation commit adds the plan and README/roadmap links,
records completion and updates the handoff. All commits are local; nothing was pushed.

**Historical position after A02 agreement:** tasks 01, 04, 03, 07 and 09 are
eligible. Task 01 is next in the registered sequence but requires qualified review;
04 needs candidate hardware/instruments and 03 needs two physical hosts. Task 07
is the first eligible software-only package in that sequence when those resources
are unavailable. Task 18 remains independently eligible after A01. Gates 01–05 and G01 HOLD remain unchanged; preparation is not acceptance.

Historical checks and counts remain in [validation](validation.md): the recorded
31-test foundation and 45-test follow-up must not be read as new runs here.

Initial plan verification on 4 October 2026 (historical): all task IDs unique; backlog 01–20 fully
covered; evidence files exist; dependency graph acyclic and every scheduled
predecessor ends before its dependent stage. Repository Markdown file-link checks
passed. Both Mermaid diagrams rendered successfully in a temporary browser preview
using Mermaid 10.9.1 (no project dependency added). Interactive selection passed
for all 79 entries; keyboard selection and history/future views passed. At content
widths 320px and 736px, measured scroll width equalled content width. Desktop
rendering was visually inspected. `python3 tools/check_links.py` and
`git diff --check` passed. External links/anchors, new experiment runs and hosted
CI are outside this planning verification. No executable behaviour changed, so
unit/RNS campaigns were not rerun for this documentation-only change.

A01 plan reconciliation on 4 October 2026: L01–L05 now record actual local commit
hashes, A01 is complete and A02 is next. All 79 task IDs are unique, backlog
01–20 is covered and the dependency graph remains acyclic with valid references.
Task IDs, dependencies, stage numbering and historical dates are preserved.
Markdown file links and `git diff --check` passed. New checks and loopback results are recorded
in [validation](validation.md); historical rendering results above were not rerun.

A02 agreement on 4 October 2026: maintainer accepted T01–T09 and the host boundary
without changes. A02 is complete locally; criteria are not physical acceptance.
Dependencies, stages and historical validation records remain unchanged.

## Task 07 completed — 4 October 2026

A02 documentation was reviewed, checked and committed separately at `b46261b`.
Task 07 adds four deterministic contact fixtures, acceptance/expiry/drop results
and eight regression tests; [runbook/evidence](research/contact-scenarios.md)
records the new validation. The earlier next-package statements are historical.
Task 09 is now next in the software sequence; 01/04/03 still need qualified
review, hardware/instruments or physical-host evidence. Task 18 remains eligible.
Task 08 has its 07 prerequisite satisfied but still requires 02/03/05/14.
Gates 01–05 and G01 HOLD remain unchanged. No push or publication occurred.

## Task 09 completed locally — 4 October 2026

The [bounded encoding comparison](research/encoding-comparison.md) provides exact
size tables and isolated desktop parser evidence for binary extensions and a
restricted CBOR profile, with bounded optional fields and key/signature placeholders.
Task 09 is complete for this desktop scope; task 04 still owns actual MCU/whole-host
memory acceptance. Task 18 is next eligible in the software sequence. Task 14's
09 prerequisite is satisfied, but physical-host task 03 remains open. Gates 01–05,
G01 HOLD and registered dependencies remain unchanged. Work is local/uncommitted;
no push or publication occurred. Earlier next-package entries remain historical.

## Task 18 completed locally — 4 October 2026

Git inspection at clean HEAD `3e247c8` confirms task 09 was committed; its earlier
uncommitted notes describe the capture state and are preserved as history. Task 07
is committed at `c0dd25b`, and A02 at `b46261b`.

[Task 18](research/prior-art.md) now provides an eight-system evidence register,
exact searches/access limits and independent reproduction of three isolated
Waycast unit-test executables at a pinned upstream revision. Source/licence/history
are established within that scope; independent physical claims and GUI reproduction
remain unverified. No upstream code was imported into Wawet. Task 18 is complete
for the agreed desk investigation; no dependency or stage numbering changed.

There is no next unblocked software package in the registered feasibility sequence.
Task 14 still requires physical-host task 03; 15 requires 14. Arrange task 01's
qualified review, task 04's hardware/instruments or task 03's two physical hosts
and clock evidence before their acceptance work. Preparation remains distinct from
acceptance; gates 01–05 and G01 HOLD persist. This follow-up is local/uncommitted;
no outreach, purchase, RF transmission, push or publication occurred.

## Task 01 dossier prepared — 4 October 2026

Task 01 now has an [exact-version review dossier](research/distribution-review.md):
dossier prepared; qualified review pending. It remains open with its existing
prerequisites. Task 18 is committed at `2f21ac5`; preceding local/uncommitted notes
are historical. No task dependencies or stages change. Gates 01–05 and G01 HOLD
persist; there is still no unblocked software implementation package.

Documentation/evidence only; no runtime changes, outreach, purchasing, RF tests,
commit, push or publication occurred in this follow-up.

## Task 01 reviewer arrangement prepared — 4 October 2026

The [reviewer arrangement package](research/distribution-review-arrangement.md) adds two UK legal-review
candidates, a community referral route, an unsent enquiry and an engagement
checklist. Starting tree was clean at `ff3df9f`, which commits the dossier;
earlier uncommitted entries remain historical. This package is local/uncommitted.
Reviewer selection, authorised contact, engagement terms and qualified written
review remain pending. Task 01 is open; gates 01–05 and G01 HOLD persist.
No stages or dependencies change: 14 still requires physical-host 03 and 09;
15 requires 14. No outreach, commissioning, spending, runtime changes, commit,
push or publication occurred. Validation is recorded in the validation document.

## Task 01 self-review direction — 4 October 2026

The maintainer declined hiring a reviewer: this is a solo free-time project.
The next package is [bounded maintainer self-review](research/distribution-review-arrangement.md) of Q01–Q07,
vendor notices and form-specific distribution decisions. Reviewer routes and the
unsent enquiry remain historical preparation; external engagement is deferred.
Self-review can advance evidence and decisions but does not satisfy the existing
qualified-review acceptance criterion. No task dependency or gate criterion is
silently relaxed; task 01 remains open and G01 HOLD persists. No outreach or
spending is needed for the bounded self-review. That review is not yet completed.

## Task 01 bounded self-review completed — 4 October 2026

The [agent-assisted self-review](research/distribution-self-review.md) assesses Q01–Q07, recovers
complete attributable ConfigObj/i2plib notices and records exact vendored
comparisons plus static macOS research-wheel observations. Notice retrieval gaps
are narrowed; modification authorship, native shipped notices/build provenance,
AI service data use and future-image scope remain unresolved. Its conservative
form-specific approach is proposed for maintainer adoption, not a recorded release
approval. Paid review is deferred; the existing qualified-review criterion remains
unsatisfied. Task 01 stays open, gates 01–05 and G01 HOLD persist. No prerequisites
or stages change. Prior local changes were preserved; this follow-up is uncommitted.
No packages installed/executed, outreach, spending, RF/road test or publication.

## Task 01 assurance decision — 4 October 2026

**DESIGN DECISION:** the maintainer explicitly chose to perform task 01 ourselves
and instructed updating the task accordingly. A documented maintainer self-review
and dated form-specific release/risk decision replace the previous mandatory
qualified external review for task 01. External advice is optional, not a required
paid prerequisite. Earlier qualified-review entries are historical and superseded
by this decision; no professional legal approval is asserted.

The [self-review](research/distribution-self-review.md) supplies the evidence assessment. Task 01 remains
open until the maintainer records adopted distribution decisions, conditions and
residual risks, including unresolved AI data-use and provenance questions. This
instruction changes the assurance method; it does not itself approve a bundle or
adopt every recommendation. G01 stays HOLD and other task prerequisites and
technical/regulatory gates remain unchanged. Restricted upstream terms and notice
obligations are not waived. Re-review changed uses, releases and shipped builds.

## Task 04 bench preparation — 4 October 2026

Starting tree was clean at `44815e3`; task 01's adopted bounded decision is committed.
The maintainer confirmed no equipment is available. The [candidate comparison and
bench runbook](research/standalone-host-bench.md) recommends Zero 2 W for the first host-only screen, compares
MCU/separate-host and constrained-endpoint arrangements, and defines equipment,
workloads, evidence and A02 evaluation. Preparation complete; task 04 remains open
for actual hardware/runtime/memory/current/startup/recovery/cost evidence. No
physical measurement, temporary workload driver or integrated readiness/validity
gate has been implemented. Next seek access to the board and measurement chain;
no purchase or external contact is authorised.

Tasks 05/02 retain 04 and 04/05 prerequisites respectively; task 03 still needs two
physical hosts and clock evidence, 14 requires 03/09, and 15 requires 14. G01 stays
HOLD. New validation is recorded separately; earlier status entries are historical.
Documentation only, local/uncommitted; no dependency/runtime/protocol changes,
package installation, upstream restricted-source review, RF/road test, commit,
push, PR or release occurred.

## Task 04 workload preparation — 5 October 2026

Starting checkout was clean at `a2f40d8`, which commits the earlier bench preparation;
its local/uncommitted status notes are historical. The standard-library host driver
now provides short correctness and twenty-minute measurement modes, bounded send
recording, full 1,024-event cycles and flushed JSONL phase/counter evidence. New
regression tests cover repeat cycles, timing orchestration, failures, interruption,
cleanup and refusal to overwrite evidence. See the [bench runbook](research/standalone-host-bench.md).

This completes the software workload preparation only. Task 04 remains open for
physical runtime/memory/current/startup/recovery and quotes; the driver does not
collect physical measurements or implement autonomous readiness/location validity.
Task 03 still needs two physical hosts and clock evidence; 05 requires 04, 02
requires 04/05, 14 requires 03/09 and 15 requires 14. G01 remains HOLD. New validation
is recorded separately. Work is local/uncommitted; no purchase, outreach, RF/road
trial, dependency or production API/protocol change, push, PR or release occurred.


## Task 03 timing preparation — 5 October 2026

Starting tree was clean at `a5bba59`; earlier task 04 workload preparation is
committed, and its uncommitted-status note is historical. The contact campaign now
records intended availability before discovery and worker-thread acceptance after
validation, with measured contact boundaries. Additive offline T01–T03 screening
preserves historical metrics and leaves incomplete timing HOLD. See the
[timing runbook](research/contact-campaign.md).

This completes software timing preparation only. Task 03 remains open for two
physical hosts, justified clock evidence and the full acceptance campaign. Task 04
still needs hardware/instruments/measurements/quotes; 05 requires 04, 02 requires
04/05, 14 requires 03/09, and 15 requires 14. G01 remains HOLD. Work is local and
uncommitted; no purchasing, outreach, RF/road trial, upstream-source inspection,
dependency/production-interface/protocol change, commit, push, PR or release.


## Next-package planning review — 5 October 2026

Clean starting revision `69bed67` confirms host workload and contact timing
preparation are committed; earlier uncommitted notes are historical. The
[planning-only package](next-work-package.md) selects task 04's physical host screen, then
independently eligible task 03's two-host campaign. Both require physical
arrangements; neither is completed by preparation or planning. Task 05 requires
04, task 02 requires 04/05, task 14 requires 03/09, and task 15 requires 14.
Remaining scheduled work is blocked by these predecessors or later gates.
No statuses, dependencies, thresholds or G01 HOLD decision change.
