# 0009 — Pinned local signature envelope

Status: Experimental
Date: 11 December 2026

## Context

Task 14 asks for a reference authenticated event design and measured
abuse limits, and the threat model notes that v1 is unauthenticated and a
compromised or Sybil sender can choose many fresh IDs. ADR 0004 froze v1 at
38 bytes and reserved no authenticated fields. The repository is
dependency-free, and the reference must stay reproducible and transport-
independent. Pinned local signatures are not a public trust system: they
authenticate a known operator key, not report truth or a person.

## Decision

Add an experimental version-2 envelope (86 bytes) in `wawet.security` that
wraps the frozen v1 event. The reference signature is a keyed HMAC-SHA256 over
a domain-separated, key-bound message (`"wawet.event.sign/v2\0" || key_id ||
event_body`), using only the standard library. Trust is a bounded operator
`KeyRegistry` (pin / rotate / retire; full registry refuses new pins), so a
self-minted key is rejected at verification — the primary Sybil defence.
The reference ingest path (`Ingest`) enforces the Sybil gate first, then
applies bounded, clock-injected `ReplayGuard`, `FloodGuard` and
`CorroborationTracker` guards; it is the only path that admits a frame. v1 is
unchanged; `v1` vectors remain valid.

## Alternatives

Ed25519 asymmetric signatures give a public, non-shared key model but need a
third-party crypto dependency and a key-distribution/trust-anchor story; that
contradicts the dependency-free reference and is out of scope here. A shared
MAC (this HMAC-SHA256) is the dependency-free symmetric reference and is
sufficient for the pinned-local model. Raw vote counting was rejected as
corroboration because it is Sybil-trivial; a capped, per-event score from
independent keys (per-key weight rises with age) is used instead.

## Consequences

Adds 48 bytes of envelope over v1 (16 key id + 32 tag). The 86-byte frame is
smaller than the repo's grounded research-format maxima (293-byte binary,
309-byte CBOR, per docs/research/encoding-comparison.md); the RNS
single-message budget is unspecified until card 15 and must be verified on
real hosts. The signature proves a pinned key
signed the bytes, not that the hazard is real or located as claimed. Rotation
invalidates prior tags (a deliberate cost). All bounds are finite and
clock-injected, so behaviour is deterministic and testable
(`tests/test_security.py`, 25 tests). No encryption, no public trust, and no
production broadcast profile are introduced.

## Revisit gate

Before any public radio pilot: select and benchmark an asymmetric
(asymmetric-key) scheme and its key-distribution/trust model; measure on-air
access fairness and ingress budgets on real hosts; and add adversarial
calibration of the corroboration score before it is ever surfaced. The v2
reference stays Experimental until that gate and a threat review pass.
