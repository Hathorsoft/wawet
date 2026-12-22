# Agent handoff

**Current status — 4 October 2026:** task 01 is complete for the bounded reviewed scope; see the [adopted maintainer decision](research/distribution-decision.md). Original Wawet work and optional user-installed RNS research continue with conditions; upstream redistribution and commercial bundles remain unapproved. G01 decision is GO (maintainer, 18 Dec 2026): proceed to the MVP build phase; the MCU-consolidation architecture (no separate Linux SBC) is demonstrated viable by the three-node Heltec LoRa campaign (6/6 delivered); cards 03/05/14/15 closed MVP-complete with certification/lab/measurement evidence deferred post-MVP; gates 02 and 04 resolved, gates 03 and 05 open pending that evidence; bundled-image approval still withheld. Earlier pending-adoption, mandatory-review and uncommitted-status entries below are historical. The maintainer subsequently authorised committing and pushing this decision package. The MVP transport is now a custom dependency-free LoRa broadcast stack (ADR 0011): a host transport plus a board-side SX1262 bearer with no muReticulum/RNS, bench-validated 6/6 authenticated frames across three Heltecs on 19 December 2026 (commits 1515c14, b1df493, 88661be, a1cb48a, pushed 19 December 2026); the A04 protocol/auth MicroPython port (7c7bed0) is likewise pushed. The BLE GATT control channel is now bench-proven board-to-board (card 16): a Drive peripheral stub and a central stub exchanged a framed command/result on real Heltecs (commit 82d07da); BLE pairing is now implemented as an authenticated exchange (ADR 0013/0014) — nonce-bound pair frames behind an LE-SC encryption gate, authenticated numeric comparison proven end-to-end with a real phone as central (R3-03), and per-pairing owner confirmation via the onboard SSD1306 OLED + PRG button (R3-04), bench-verified at the radio level on 21 December 2026. A GNSS/NMEA receive harness is built and host-tested (card 06); the ordered Lobamop L76K modules arrived early and were fitted to the dedicated SH1.25-8 GNSS ports of two V4.3 boards on 21 December 2026, with first-hardware reception **proven** on 21 December after an RX-pin correction (the module TX lands on GPIO39, not the GPIO38 an earlier spike listened on: 150 sentences at 9600 in 15 s; `$GPTXT ANTENNA OPEN` is expected and inert with the carrier's integrated passive antenna, since Quectel confirms passive antennas are not detectable), fix/TTFF measurement underway via a 10-minute acquisition run, pending sky view.

**Update (22 December 2026):** the best-of-both location hybrid (`wawet_location.py`,
ADR 0012), NVS pairing-state persistence (`wawet_store.py`) and a BLE wire-contract
options doc (`ble-wire-contracts-options.md`, awaiting the maintainer's decision)
are now implemented or drafted; `todo.md` is the consolidated indoor-development
plan. Host gate green at 313 tests.

Snapshot: **4 October 2026**, after initial foundation implementation and local
validation. This file is sufficient to understand the work without the founding
chat; linked documents contain the detailed specifications and evidence.

## Goal and current stage

Wawet should let an ordinary person plug a small inexpensive appliance into a
car, report common hazards by touch and benefit nearby users. The broader
ecosystem should support other communications applications and bearers. The
principle is sophisticated network, simple edge device. Hathorsoft intends to
sell official hardware; lawful third-party implementations and commercial
derivatives are permitted. Basic use must not require a cloud service or fee.

The foundation iteration is implemented locally. Radio, host-processing,
security, product-cost and regulatory feasibility remain open. This is phase 0,
not a product launch. A £30–£50 retail price is an aspiration to test.

The foundation is recorded in focused **Conventional Commits**, following
`1323fc6`, the ninth project-history milestone. The original concept notes and
milestone history are preserved. No remote push was performed for this handoff.
Check Git rather than assuming this snapshot is still current; another
user/agent may have committed or published subsequently.

## What works

- Multi-vehicle demo: a 38-byte hazard produces an alert 1.3 km ahead, filters
  the opposite direction, suppresses a duplicate, models an outage and expires.
- Versioned language-independent envelope with field validation, two canonical
  vectors, geographic/directional relevance and safe unknown-category handling.
- Bounded receive state and simulated delivery queue; ID conflicts, malformed
  input, future timestamps and expired reports are handled explicitly.
- Application logic accepts a swappable transport and injected clock; no radio
  frequency, RNS API or persistent reporter identity is embedded in the frame.
- Independently configured RNS 1.5.5 processes exchange exact application bytes
  over loopback TCP. This narrow experiment uses PLAIN destinations: it is
  neither authenticated nor routed and does not constitute a production adapter.
- 31 tests passed, plus Ruff lint/format, strict mypy, local file links and
  dependency checks. An offline wheel installation passed with no RNS installed.
  See [validation](validation.md) for commands, evidence and the repository tree.

## Code map and contracts

| File | Responsibility / entry point |
| --- | --- |
| [protocol.py](../packages/wawet/protocol.py) | Immutable `RoadEvent`, validation, `encode`/`decode`; [wire specification](../protocol/road-event-v1.md) is authoritative for v1 |
| [geo.py](../packages/wawet/geo.py) | `Position`, spherical distance/bearing and approximate relevance; not lanes or map matching |
| [vehicle.py](../packages/wawet/vehicle.py) | `Vehicle.report`, delivery validation/retention and `alerts`; local `Identity` is not an RNS key |
| [transport.py](../packages/wawet/transport.py) | `EventTransport.subscribe/send/close`, callback and `Delivery` metadata |
| [lora_transport.py](../packages/wawet/lora_transport.py) | Custom dull LoRa broadcast transport; the MVP bearer (ADR 0011), no RNS |
| [rns_adapter.py](../packages/wawet/rns_adapter.py) | Optional Reticulum adapter at the `EventTransport` seam (ADR 0010); not the MVP path |
| [simulation.py](../packages/wawet/simulation.py) | Manual clock, named endpoints, contact links, bounded deterministic delayed delivery |
| [demo.py](../packages/wawet/demo.py) | Reproducible three-vehicle CLI demonstration |
| [tests](../tests) | Protocol vectors, bounds, application lifecycle, link loss, rate/capacity and geometry regression tests |
| [RNS spike](../tools/rns_spike.py) | Isolated real API experiment with timeouts/cleanup; optional [pinned requirements](../tools/rns-requirements.txt) |

Expiry uses the injected application clock. `alerts()` recomputes relevance
against the vehicle's current position but preserves first receive time.
Retention is pruned on access; there is no background erasure task. Global
rate limiting protects local processing but is not Sybil or on-air protection.
Links must exist at transmission and delivery; reconnecting does not replay
missed messages. There is no automatic forwarding or store-and-forward.

## Decisions versus experiments

Accepted: monorepo, Python foundation, application/transport separation,
simple-edge responsibility principle and original-work licence scope.
Experimental: Reticulum product suitability and fixed compact encoding.
Proposed/unresolved: hardware parts/host, production transport/security,
BLE command bodies/pairing and commercial radio profile. Decided 19 December
2026: the location/time source is an onboard GNSS module (ADR 0012; the
maintainer ordered a Lobamop L76K four-pack (fitted to the V4.3 boards' GNSS
ports 21 December 2026), superseding the earlier no-spend hold) and MVP key
provisioning uses pre-provisioned bench keys (BLE pairing since implemented,
ADR 0013/0014).

Read [ADRs](architecture/adr/README.md) for rationale. A changed decision needs
evidence and an ADR update, not an unsupported assumption. The full product
brief is represented in [vision](vision.md), [Drive requirements](../devices/drive/docs/product-requirements.md),
[concepts/costs](../devices/drive/docs/hardware-concepts.md),
[feature matrix](../devices/drive/docs/feature-matrix.md),
[BLE draft](../devices/drive/docs/ble-gatt.md) and
[roadmap](roadmap.md). No access to the original attachment is necessary.

## Material risks and deferred work

1. A cheap autonomous Reticulum-compatible application host is unproven; an
   RNode modem alone does not close this requirement.
2. Real moving-peer delivery, total legal airtime and useful participation
   density have not been measured.
3. Current Reticulum/LXMF terms include use restrictions. Do not assume MIT
   or unrestricted compatibility of a bundled product; [licensing](../LICENSING.md)
   separates original-work scope from dependencies.
4. Paper economics can exceed net consumer revenue even before margin. No
   current supplier quotes or certified BOM establish the target price.
5. Public reports remain unauthenticated; spoofing, tampering, Sybil attacks and
   radio flooding are unsolved. There are no confirmations/disputes or trust scores.

A hardware-validated MicroPython port of the wire protocol and authenticated
envelope exists at [Drive firmware](../devices/drive/firmware/README.md) —
bit-exact with the CPython reference on three Heltec boards (A04 groundwork; the
device build lacks `hmac`, so HMAC-SHA256 is done per RFC 2104). The custom LoRa
MVP bearer now also exists on-device: `wawet_lora.py` drives the SX1262 directly
with no muReticulum/RNS and was bench-validated 6/6 authenticated frames across
three Heltecs (ADR 0011, 19 December 2026). A Drive app core scaffold
(`wawet_app.py`) now ties that bearer into a board-side event loop (v2
verification, the host-style ingest guards and D03 location withholding) and
passed 12/12 on-device (commits pushed; post-review hardening and on-device evidence committed on top). Complete drive firmware
beyond that scaffold (GNSS, UI, power, BLE pairing), mobile frontend, custom
CAD/PCB/enclosure, signed update path, manufacturing qualification or
certification still do not exist.
No real radio or vehicle experiment was performed. Read [adversarial review](architecture/adversarial-review.md),
[threat model](security/threat-model.md), [privacy](security/privacy.md),
[UK regulation](research/uk-regulatory.md) and
[human factors](../devices/drive/docs/human-factors.md) before a pilot.

## Next work and acceptance

Use the requested item in the [20-task backlog](community/backlog.md); it has
acceptance criteria. The next five priorities are:

| ID | Task | Required outcome |
| --- | --- | --- |
| 01 | Reticulum/LXMF distribution scope | Exact-version rights/restrictions and a documented reviewed release approach; an agent cannot substitute for legal approval |
| 02 | Two regional RNode units | Exact supported board revisions, antenna/profile and current quotes; no purchasing commitment inferred |
| 03 | Authenticated RNS delivery/contact churn | Two isolated hosts, SINGLE destinations, discovery/latency/loss evidence, timeouts and stale-queue handling |
| 04 | Standalone application host | Actual processing/network capabilities, memory/current/cost measurements |
| 05 | UK profile/conformity plan | Exact device classification, band/access/power/antenna configuration and current standards/lab review |

For the next software-only implementation, **03** is the clearest continuation:
extend the isolated experiment first, record results, then promote an adapter
only if its lifecycle, authentication semantics, callback serialisation, bounded
state, expiry and shutdown are genuinely tested. This does not close radio or
product feasibility gates. Tasks 07 and 09 are bounded alternative contributor
work for contact scenarios and encoding comparisons.

Finish each task with executable/reproducible evidence, updated documentation,
remaining limitations and a clear statement of what was committed/published.
Do not manufacture field results, quote estimates as prices or label a stub
implementation as integration.

## Feasibility follow-up — 4 October 2026

The [gate review pack](research/feasibility-gates.md) adds distribution/host/radio/lab
briefs and a separate signed SINGLE loopback experiment. All five gates remain
unresolved; prototype investment is on hold. Physical-host contact runs,
qualified reviews, delivered quotes and host measurements remain open. No
production adapter, radio transmission, purchasing or remote publishing occurred.

## Contact characterisation continuation — 4 October 2026

The [campaign harness and runbook](research/contact-campaign.md) add repeated
signed SINGLE events, timed TCP-interface windows, socket reconnection, bounded
overload/recovery, JSONL evidence and offline analysis. Production interfaces and
v1 vectors are unchanged. The earlier local work is preserved. Physical-host
execution remains pending; gate 03 and prototype HOLD remain open. No equipment
purchase, radio transmission, external outreach or remote publication occurred.

[Local results](research/contact-campaign-results.md): 490/490 full campaign trials
and 26/26 final-source smoke trials completed without worker failures; the final
contributor check passes 45 tests plus links/lint/format/types. Exact source and
raw records are archived. All measurements remain single-host controlled IP
observations; no clock-certified cross-host latency or radio result is claimed.

## A01 completed — 4 October 2026

All existing local research/source/evidence was reviewed and committed locally:
`ae4ba6e` (signed spike, queue test and initial evidence) and `e42ae0e` (contact
campaign, feasibility briefs, tests and verified historical/new evidence). The
project-plan documentation commit records A01 completion. Nothing was pushed.

New [validation](validation.md) passed 45 tests and contributor checks using
Ruff 0.16.9/mypy 2.3.1, dependency checks, all three signed-spike scenarios and
26/26 sequential smoke trials. Historical archive/source hashes and offline
summaries reproduced exactly. No executable corrections, protocol changes or
production adapter were needed. Hosted Python 3.12/3.13 remains unverified.

The current next package is **A02: agree feasibility thresholds and host role**;
see the [task register](project-plan.md). The earlier recommendation to extend
software task 03 has now been prepared, not accepted: physical hosts and clock
uncertainty evidence remain outstanding. Task 18 is independently eligible after
A01. Gates 01–05 remain open and prototype investment remains HOLD.

## A02 drafted — 4 October 2026

The [threshold/host-role proposal](research/feasibility-thresholds.md) now provides
T01–T09 targets, measurement methods and worked HOLD/REVISE cases. Maintainer
agreement is pending, so A02 remains open; no feasibility gate is closed. Hardware,
instruments, physical hosts, quotes and qualified reviews remain outstanding.
Task 18 remains independently eligible. This follow-up is local documentation
only; no runtime changes, new experiments, purchases, outreach or publication.

## A02 completed — 4 October 2026

The maintainer agreed to [T01–T09 and the host boundary](research/feasibility-thresholds.md)
without changes. A02 is complete locally; the preceding draft entry is historical.
Tasks 01/04/03/07/09 are eligible, with physical resources and qualified reviews
still outstanding. Task 07 is the first software-only package in the registered
sequence if those resources are unavailable; task 18 remains independently eligible.
Gates 01–05 and investment HOLD remain open. Documentation remains uncommitted.

## Task 07 completed — 4 October 2026

A02's existing agreement/documentation was validated and committed separately at
`b46261b`. [Task 07](research/contact-scenarios.md) adds a typed four-fixture runner
(`python -m wawet.scenarios`, with `--scenario`/`--json`), acceptance observation,
delivery/expiry/drop metrics and eight regression tests. All 53 tests, local links,
Ruff lint/format and strict mypy passed; the existing demo passed and two fresh
CLI JSON runs were byte-identical. Source/environment hashes and results are linked
from the runbook. Application/transport contracts and frozen v1 vectors remain
unchanged. Results are deterministic unauthenticated simulation only.

Task 09 is the next software package. Tasks 01/04/03 retain their external/resource
blockers; task 18 remains independently eligible. Task 08 now has task 07 completed
but still needs 02/03/05/14 and reviewed RF setup. Gates 01–05 and investment HOLD
persist. Hosted Python 3.12/3.13 is unverified; no purchase, outreach, transmission,
road trial, push or publication occurred. Earlier uncommitted entries are historical.

## Task 09 completed locally — 4 October 2026

The [encoding comparison](research/encoding-comparison.md) adds an isolated
standard-library research CLI, bounded binary and restricted CBOR codecs,
regression tests and raw size/timing/allocation evidence. Maximum placeholder
messages are 293/309 bytes. Production APIs and frozen 38-byte v1 remain unchanged.
Task 09's desktop comparison is complete; actual MCU/whole-host T06 measurement
remains task 04 and ADR 0004 stays Experimental. Task 18 is next eligible; task 14
still requires physical-host task 03. Gates 01–05 and G01 HOLD persist. This work
is uncommitted locally; no purchase, outreach, RF test or remote publication.
See the new validation entry for commands/results; earlier records are historical.

## Task 18 completed locally — 4 October 2026

Starting tree was clean at `3e247c8`: task 09 is committed, superseding its earlier
uncommitted handoff status without rewriting the historical entry. Task 07 and
A02 are committed at `c0dd25b` and `b46261b`.

The [prior-art review](research/prior-art.md) and linked evidence cover eight
systems. Waycast now has verified attributable source, GPLv3 text, pinned Git
history/tags and three independently reproduced upstream unit-test executables.
Independent radio/moving-contact/security claims and first-publication chronology
remain unresolved; full GUI reproduction was not attempted. No third-party source
was imported into Wawet, and no dependency/runtime/protocol change occurred.

Task 18 is complete for the agreed desk scope. Its completion unlocks no registered
dependent task. There is no remaining unblocked software package in the feasibility
sequence: task 14 still requires physical-host 03, and 15 requires 14. Next arrange
qualified review for 01, candidate hardware/instruments for 04 or two physical hosts
and clock evidence for 03. All five feasibility gates and G01 HOLD remain open.
New documentation checks are in [validation](validation.md); no unit/RNS campaign
rerun was needed. This follow-up is local/uncommitted; no purchase, outreach, RF
transmission, road trial, commit, push or publication occurred.

## Task 01 dossier prepared — 4 October 2026

The exact-version [distribution review dossier](research/distribution-review.md) and
seven-artefact register are prepared. Qualified review remains pending; task 01
is open. Starting tree was clean at `2f21ac5`, which commits task 18 and supersedes
its earlier uncommitted capture notes. No physical resources or reviewer are
available. Gates 01–05 and G01 HOLD persist. The next action is arranging review,
not treating the dossier as acceptance.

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

## Task 14/15 design commits and hardware inventory — 11-17 December 2026

Commits `6cb3e8c`, `d77e4e6`, `41b254f` and `07f9807` (11 December 2026) add
the experimental v2 authenticated event envelope (86-byte keyed HMAC-SHA256
frame wrapping the frozen v1 event), ADR 0009, the road-event v2
specification and the threat-model update; `39be0e1` and `b289f29` (11
December 2026) complete and cross-reference the task 15 privacy and retention
review. The v1 wire format and vectors are unchanged; the v1 spec carries a
cross-link to v2 only. A 17 December 2026 audit mapped every task 14 and 15
acceptance item to the committed evidence with no gaps found; the task
register rows for 14/15 now cite this evidence. Both tasks remain **Open**
pending physical-host task 03 evidence, the required future
data-protection assessment and maintainer acceptance; no task was marked
complete and no gate changed.

The maintainer hardware inventory (3x Heltec WiFi LoRa 32 V4.3, 2x Guition
JC4827W543 touchscreens, 1x XIAO nRF52840 + Wio-SX1262, 1x Pi Pico 2 W, plus
Linux servers for development) is recorded in
[standalone-host-bench.md](research/standalone-host-bench.md). The owned
Heltec boards were desk-verified in
[rnode-v4-verification.md](research/rnode-v4-verification.md): upstream RNode
firmware 1.86 supports the V4.3 PA/LNA boards and the 863-870 MHz variant
covers the proposed 868.3 MHz profile centre, but antenna gain, exact PCB
revision and the installer mapping remain unresolved. Task 03's two-host
requirement may be satisfiable by maintainer Linux servers subject to
confirming private-LAN reachability and a documented clock method; task 04
still requires a small Drive-class Linux SBC candidate and calibrated
instruments. No purchase, outreach, RF transmission, board flashing, gate
flip, push, PR or release occurred.

## Heltec MCU consolidation spike — 18 December 2026

With maintainer authorization, conditional on a preserved reset path, the two
owned Heltec WiFi LoRa 32 V4.3 boards were flashed with MicroPython v1.29.0 and
the community muReticulum stack. Each board had a full 16 MB factory flash
backup taken first, preserving the reset path. WiFi credentials were written
only into each board's device config - not echoed, memorized or recorded on any
card. The stock muReticulum config ships the LoRa interface enabled at 22 dBm,
so every uploaded config removes LoRa entirely: UDP-interface only, leaf node,
no RF. No LoRa RF was transmitted.

On-target spike results are recorded in
[mcu-consolidation-feasibility.md](research/mcu-consolidation-feasibility.md)
(commits 5cba3fa and df571c0). Phase 1 (no-RF init) left ~1.85 MB free RAM on
both boards, ~7.5-9.7 s to ready, with identity persistence confirmed. Phase 1b
(two-node muReticulum-over-WiFi LXMF on the home LAN) first showed a one-sided
peers=0 exchange; the root cause was a harness defect - the test never called
rns.run(), so no RX poll loop was created - not the network, since a
board-to-board UDP probe confirmed no AP isolation. The symmetric re-run
confirmed two-way exchange: both boards logged peers=1 sent=1 delivered=1
failed=0 received=1 with delivery proof and intact content. Phase 2a ported the
frozen v1 protocol encode/decode to MicroPython and reproduced both frozen
vectors byte-exactly on target (38-byte frame, PASS 2/2). Phase 2b filled a
1024-event Vehicle store on target: 315,856 bytes (~308 B/event), inside the T06
75% budget (~1.54 MB of ~2 MB usable), ~512 KB total with the muReticulum stack.

Board Wawet-7954 (the second unit) dropped into the ESP32-S3 USB-Serial-JTAG
EPROTO loop during testing (Errno 71 on the DTR/RTS ioctl after a hardware-reset
attempt); software retries re-trigger it, so it needs a physical unplug/replug.
Phase 2 was measured on Wawet-7288 - same hardware and firmware, so identical
results are expected. Results were noted on Trello card 04 (read-back verified).
No card was marked complete, no gate was flipped, G01 remains HOLD, and commits
5cba3fa and df571c0 are local awaiting the maintainer push (background-triggered
turns cannot push).

## Custom LoRa replacement complete — 19 December 2026

The MVP transport no longer relies on Reticulum/muReticulum. A custom,
dependency-free LoRa broadcast stack replaces Reticulum's role for the MVP and
reuses the authenticated v1/v2 envelope without adding a second crypto path.

- Host side: `packages/wawet/lora_transport.py` — a dull broadcast byte link
  behind the `EventTransport` seam, with `SimulatedRadioLink` for tests and 9
  tests including an AST guard that the module imports neither `rns` nor
  `reticulum`; commit `1515c14`, ADR 0011 `b1df493`.
- Board side: `devices/drive/firmware/wawet_lora.py` drives the SX1262 directly
  through the on-board `lora-sx126x` driver (no muReticulum/RNS/LXMF), gating
  every transmit with listen-before-talk on the authorised 5 dBm bench cap;
  `test_lora_bearer.py` is the on-device harness; commit `88661be`.
- Hardware validation (authorised 5 dBm bursts): a receive-only init gate on all
  three Heltecs, then a three-node authenticated exchange delivering and
  verifying 6/6 v2 frames with zero CRC or verify failures; ADR 0011 + register
  updated `a1cb48a`.
- All five commits (`7c7bed0`, `1515c14`, `b1df493`, `88661be`, `a1cb48a`) were
  pushed to `origin/main` on 19 December 2026 after maintainer instruction; the
  gate is green at 126 tests.

A04 remains open: GNSS, tactile UI, power management and BLE pairing are still
ahead, plus field discovery/latency/airtime measurement (A05/G02). No gate was
flipped and no card was marked complete by this transport work alone.

## Drive app core scaffold — 19 December 2026

The A04 Drive app core is scaffolded on top of the validated bearer:
`devices/drive/firmware/wawet_app.py` runs a board-side poll loop that verifies
each received frame against the pinned-key registry over the v2 envelope
(rejecting unverified frames outright), applies the ingest guards modelled on
the host `Vehicle` pipeline (rate limit, expiry, future, duplicate/id-conflict,
capacity), and reports by signing a v1 `RoadEvent` from the location seam +
clock. The location source is an agnostic `LocationProvider` seam (onboard
GNSS per the card 06 decision); the `NoLocation` default withholds reports
when there is no fresh fix (D03).

- Host: `tests/test_wawet_app_host.py` (24 tests); on-device: `test_app_core.py`
  passes 12/12 on Wawet-7288 (`DEVICE_TEST_EXIT 0`); a receive-only integration
  smoke wired `DriveApp` to the real SX1262 bearer (`INTEGRATION_SMOKE_OK`, no
  crash). Full gate green at 160 tests.
- Commits `7ece972` (scaffold), `0af1faa` (on-device test) and docs `e70bc91`/
  `10b7aa2` are pushed to `origin/main`; post-review hardening (robustness
  fixes, an inert-after-`close()` contract, guard-boundary tests) and the raw
  on-device transcripts (`devices/drive/firmware/evidence/`) are committed on
  top.

A04 remains open: the scaffold is partial, with GNSS/time, tactile UI, power and
BLE integration still ahead, and host-to-board wire interop untested. No gate
was flipped and no card was marked complete by this work alone.

## GNSS decision, study and NMEA receive core — 19 December 2026

Card 06 advanced without flipping any gate: the location/time direction is
recorded in ADR 0012 (onboard GNSS supplies time and location), a desk study
compared three candidate module classes against vendor datasheets
(`docs/research/gnss-module-candidates.md`, 28-source ledger; reseller listings
contradicted the primary docs on Galileo/SBAS support and were not adopted),
and the maintainer ordered a Lobamop L76K four-pack from Amazon UK (expected
~22 December; the L76K is Candidate A). The inventory note lives in
`docs/research/standalone-host-bench.md`.

The receive half of the spike is pre-built and host-tested: `wawet_gps.py`
(dependency-free NMEA-0183 parser — GGA/RMC/ZDA any talker, checksum-verified,
e5 coordinates, pure-integer UTC epoch, `GpsFix` duck-typing `wawet_app.Fix`,
D03 freshness gate = RMC 'A' + coordinates + time) with 29 host tests, plus
`test_gps_spike.py`, a receive-only on-device harness (UART GPIO38 at 9600
8N1, VGNSS_Ctrl GPIO34 enable, no RF, no flash). The dry run passed on
Wawet-7288 (`DEVICE_TEST_EXIT 0`, `seen=0` with no module fitted); the gate is
green at 189 tests. Commits `6751b2b`, `6c8f01c`, `d248418`, `3fc07eb`,
`93e3171`, `94e9d67` were pushed to `origin/main` on 19 December after
maintainer instruction.

Trello card 06 carries the decision, study, order and harness comments; its
checklist stands at 3/4 (the accuracy/cost/power comparison stays open until
bench evidence exists). Next: on arrival, inspect the carrier (genuine Quectel
marking, cable/antenna contents, SH1.25-8 plug fit), run the spike (if all
checksums fail the carrier may ship at 38400/115200), then take cold/warm TTFF
and time-validity measurements. App-core `LocationProvider` integration is
deliberately deferred until the module is physically validated.

## GPS core adversarial review and remediation — 19 December 2026

The maintainer ordered an independent adversarial review of the GPS/NMEA
receive core (option 3 of the next-branch choice, "3 then 1") before Monday's
hardware run. A fresh-context reviewer returned **fail-closed (passed=false)**:
three logic errors, three design concerns, eight suggestions. Every blocking
finding is remediated and verified:

- **Hardware polarity (logic error 1):** `test_gps_spike.py` drove VGNSS_Ctrl
  (GPIO34) HIGH as a "power enable", but VGNSS_Ctrl gates an AO3401A P-FET
  high-side switch and is **active-LOW** (Heltec V4.x schematic Q7; chiptron.eu
  "logic 0 = on"; an OpenELAB bring-up thread for this board + L76K). Driven
  high, the module would have stayed unpowered on the bench (seen=0,
  misdiagnosed as a wiring fault). Fixed to drive LOW; the S3R8 octal-PSRAM
  variant caveat (GNSS power moves to GPIO42) is documented and a no-sentences
  diagnostic was added. The research doc's open polarity question is resolved.
- **Non-finite coordinates (logic error 2):** a checksum-valid sentence carrying
  "-inf"/"nan" in a coordinate field raised OverflowError/ValueError out of
  `feed()`, breaking the never-raises-on-garbage contract. `_to_e5` now rejects
  non-finite values and requires a decimal point.
- **Range hole (logic error 3):** "9030.0000,N" passed the old `degrees > 90`
  check (90 is not > 90) and yielded an impossible 90.5-degree latitude. The
  final decimal is now bounded by max_deg (90/180).
- **D03 staleness/contradiction (design concern 1):** a malformed time or date
  field kept the previous valid value (a stale time could ride along with a
  fresh position through the gate), and a GGA quality-0 no-fix could be
  contradicted by RMC 'A'. Malformed time/date now clear the field, and
  freshness additionally requires that a seen GGA has not declared no-fix.
- **UART tx fallback (design concern 2):** removed - it constructed the GPIO39
  tx pin the receive-only contract forbids; rx-only now, with init failure
  surfacing as `GPS_SPIKE_ERROR` / exit 2.
- **Test quality (design concern 3):** the tautological `check(name, True)` in
  the on-device harness is a real assertion, and 10 host regression tests (one
  per fix) plus 3 new on-device checks pin the behaviour.

Verification: host suite 39/39 (was 29), repo gate green at 199 tests, on-device
parse validation 23/23 on Wawet-7288 under MicroPython v1.29 (the new
inf/range/GGA-contradiction checks included). Commit `fc75b3c` (code) plus the
docs commit that follows. Real-module bench evidence still pending the L76K
arrival (~22 December); next branch is BLE design + feasibility (card 16).

## BLE owner confirmation bench-verified and GNSS hardware arrival — 21 December 2026

**BLE pairing (D07, card 16).** The authenticated BLE control-channel ownership
flow is implemented and bench-proven; the design lives in ADR 0013/0014 and
[ble-gatt.md](../devices/drive/docs/ble-gatt.md), with the dependency-free
policy core in `devices/drive/firmware/wawet_pairing.py` (270-test host suite
green at head). Authenticated numeric comparison was proven end-to-end with a
real phone as BLE central (R3-03, `be4c197`: matching number, `enc=1 auth=1`,
pair status `0x00`). Per-pairing owner confirmation (R3-04) — LE-SC number on
the onboard SSD1306 OLED, PRG button (GPIO0) gating `gap_passkey` plus a
single-use flag (`6530df5`), with the dropped-link `gap_passkey` call guarded
against `OSError` (`dc1380d`) — is now **bench-verified at the radio level**: on
21 December 2026 a button press gated the confirmation, the Drive OLED and the
phone showed the same numeric-comparison number (850301), and the link reached
`enc=1 auth=1` / `BOND_BONDED`. That run paired through Android Bluetooth
settings (no probe app), so the app-layer pair-command frame under owner
confirmation stays covered by the host tests and the R3-03 full-flow run; a
combined probe-app run is the optional next evidence. Round-3 adversarial
findings are largely remediated (reassembly `2dc96e3`, op-table `430e3c7`,
entropy floor `e5d34e4`); R3-08 (re-pair proof wire reachability) and R3-09
(authenticated-connect wire protocol) remain open.

**GNSS hardware (card 06, ADR 0012).** The Lobamop L76K four-pack arrived ahead
of its ~22 December estimate; the maintainer fitted modules to the dedicated
SH1.25-8 GNSS ports of bench Heltec WiFi LoRa 32 V4.3 boards (confirmed
HTIT-WB32LAF, ESP32-S3R2 — VGNSS_Ctrl GPIO34 active-LOW, GPIO42 GNSS_RST). The
first spike run (board `7c0c5f907cf0`) captured **0 NMEA sentences**, and a
diagnostic sweep (baud 9600/38400/115200, power via GPIO34/GPIO42, reset
release, wake high/low) also saw zero bytes — which did not establish a
hardware fault. Root cause: the spike listened on **GPIO38, the board→module TX
net**; the module TX lands on **GPIO39** (Heltec factory test `Serial1 RX=39,
TX=38`; Meshtastic `GPS_RX_PIN 39`; the datasheet's GNSS_RX/GNSS_TX labels are
module-pin perspective). With the corrected bring-up (GPIO34 low, GPIO42 low
pulse → high, GPIO40 high, ~2 s settle) and RX on GPIO39, the module produced
**4,170 bytes / 150 sentences in 15 s at 9600**, including
`$GPTXT,01,01,01,ANTENNA OPEN` — expected and inert, since the L76K carrier's
integrated passive patch antenna is not detectable (Quectel: antenna detection
measures VDD_RF current, zero for a passive antenna) — and no fix yet (cold
start). **Reception is proven on hardware**; `test_gps_spike.py` +
`wawet_gps.py` and all pin claims in code/docs were corrected in the same pass.
Receive-only; no RF transmitted. Card 06 stays open pending TTFF/time-validity
measurement (a 10-minute acquisition run is underway; sky view governs fix
timing, not the antenna).

No gate was flipped and no card was marked complete by this work; the Trello
card 16 comments are read-back verified.
