# 0006 — Open-source licensing scope

**Current status — 4 October 2026:** task 01 is complete for the bounded reviewed scope; see the [adopted maintainer decision](../../research/distribution-decision.md). Original Wawet work and optional user-installed RNS research continue with conditions; upstream redistribution and commercial bundles remain unapproved. G01 decision is GO (maintainer, 18 Dec 2026): proceed to the MVP build phase; the MCU-consolidation architecture (no separate Linux SBC) is demonstrated viable by the three-node Heltec LoRa campaign (6/6 delivered); cards 03/05/14/15 closed MVP-complete with certification/lab/measurement evidence deferred post-MVP; gates 02 and 04 resolved, gates 03 and 05 open pending that evidence; bundled-image approval still withheld. Earlier pending-adoption, mandatory-review and uncommitted-status entries below are historical. The maintainer subsequently authorised committing and pushing this decision package.

Status: Accepted
Date: 4 October 2026

## Context

Owner chose open designs with commercial derivatives and protected branding. Current RNS/LXMF are not plain MIT.

## Decision

Apache-2.0 original software/specs, CC BY 4.0 prose, CERN-OHL-S v2 future original design source; preserve all upstream obligations.

## Alternatives

GPL/LGPL/MPL still allow sales; source-available exclusive-sales restrictions conflict with genuine open source. CERN P/W/S offer different hardware reciprocity.

## Consequences

No exclusive Hathorsoft sales right. Upstream restricted dependencies are optional and separately labelled; commercial bundle requires exact-version review.

## Revisit gate

Before hardware/RNS distribution verify notices, reciprocal source and use restrictions. See ../../../LICENSING.md.

## Evidence follow-up — 4 October 2026

The [task 01 self-review](../../research/distribution-self-review.md) records
recovered notices, source comparisons and research-wheel observations, with
form-specific recommendations and explicit AI/tooling/provenance gaps. The
maintainer chose self-review rather than hiring; paid review is deferred.
Original-work licence decisions and the existing qualified-review gate are
unchanged. Self-review is not qualified approval; task 01 remains open. Any later
replacement of the gate with maintainer risk acceptance requires an explicit
recorded decision, rather than treating the original gate as satisfied.

## Task 01 assurance decision — 4 October 2026

**DESIGN DECISION:** the maintainer explicitly chose to perform task 01 ourselves
and instructed updating the task accordingly. A documented maintainer self-review
and dated form-specific release/risk decision replace the previous mandatory
qualified external review for task 01. External advice is optional, not a required
paid prerequisite. Earlier qualified-review entries are historical and superseded
by this decision; no professional legal approval is asserted.

The [self-review](../../research/distribution-self-review.md) supplies the evidence assessment. Task 01 remains
open until the maintainer records adopted distribution decisions, conditions and
residual risks, including unresolved AI data-use and provenance questions. This
instruction changes the assurance method; it does not itself approve a bundle or
adopt every recommendation. G01 stays HOLD and other task prerequisites and
technical/regulatory gates remain unchanged. Restricted upstream terms and notice
obligations are not waived. Re-review changed uses, releases and shipped builds.
