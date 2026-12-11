# Experimental authenticated event envelope v2

SPDX-License-Identifier: Apache-2.0

Status: Experimental. Version 2 is a research authenticated envelope that
wraps the frozen [version 1](road-event-v1.md) event. It is a **pinned local
signature**, not a public trust system: only keys pinned by an operator in a
`KeyRegistry` sign validly, so a self-minted key is rejected outright. It does
not identify a person and does not establish that a report is true. It is a
local-model reference for the task-14 authenticated design, not a production
broadcast profile. See [ADR 0009](../docs/architecture/adr/0009-authenticated-envelope.md).

## What v2 adds and what it does not

v2 adds a key id and a keyed signature around an unchanged v1 event. It does
not add encryption, free text, accuracy or lane context. The v1 event layout,
bounds and semantics are unchanged; v2 only frames and signs it. A v2 frame is
rejected unless its embedded event itself is a valid v1 event.

The reference signature is a keyed **HMAC-SHA256** built on the standard
library, so the envelope preserves the repository's dependency-free invariant.
Ed25519 asymmetric signatures are a gated public-deployment upgrade
(see ADR 0009 revisit gate), not part of this reference build.

## Wire representation

Exactly **86 bytes**, network byte order (big endian), no padding, compression
or checksums beyond the keyed signature. The embedded event body is the v1
event with its 3-byte magic/version header removed (35 bytes).

| Offset | Bytes | Field | Notes |
| --- | --- | --- | --- |
| 0 | 2 | Magic | `a7 e2` |
| 2 | 1 | Version | `02` |
| 3 | 16 | Key ID | Opaque operator-pinned identifier |
| 19 | 35 | Event body | v1 event, minus its `a7 e1 01` header |
| 54 | 32 | Signature | HMAC-SHA256 tag, keyed by the pinned secret |

## Signing domain

The tag is the keyed MAC over a single, domain-separated, key-bound message:

```text
message  = "wawet.event.sign/v2\0" || key_id || event_body
tag      = HMAC-SHA256(secret(key_id), message)
```

- The fixed protocol-scoped prefix (`wawet.event.sign/v2\0`) is domain
  separation: a tag cannot be transplanted across protocols or versions.
- Binding `key_id` into the message is key separation: a tag valid for one
  key does not verify under another.
- Binding the exact event body binds every v1 field.

## Key lifecycle

Trust is a bounded, operator-managed `KeyRegistry` of `key_id -> secret`
pairs:

- **Pin** a key before it may sign; a full registry refuses new pins.
- **Rotate** replaces the secret under the same key id; old tags then fail.
- **Retire** revokes a key; its tags no longer verify.
- A key that is not pinned (self-minted) is rejected at verification. This is
  the primary **Sybil** defence in the pinned-local model.

## Replay, flood and corroboration limits

Reference receivers layer bounded, clock-injected guards over verification:

- **Replay**: suppress identical event id + bytes (`duplicate`); treat the same
  id with different bytes as a `conflict`; evict on a bounded LRU and by
  event expiry.
- **Flood**: per-key sliding-window rate limit; deny over the window; bound the
  number of tracked keys.
- **Corroboration**: aggregate *independent, verified* keys on the same event
  with a per-event score cap and a per-key weight that rises with age. A key's
  own history is not corroboration of it (the activity-credit inversion is
  fixed); it is not a raw signature count, and replay of the same observation
  adds nothing.

All bounds are finite and driven by injected clocks so the simulator and tests
stay deterministic and reproducible.

## Payload budget

v1 is 38 bytes. v2 is 86 bytes = the 38-byte v1 event plus 48 bytes of
envelope (16-byte key id + 32-byte signature). The 86-byte frame is smaller
than the repo's grounded research-format maxima (293-byte binary, 309-byte
CBOR); the RNS single-message budget is unspecified until card 15 and must be
verified on real hosts before a pilot. See the
[encoding comparison](../docs/research/encoding-comparison.md) for the
maximum-size binary reference used to size the authenticated envelope.

## Tests

`tests/test_security.py` exercises round-trip and size, domain separation
across keys, field binding, wire fuzz, key pin/rotate/retire and full-registry
refusal, replay new/duplicate/conflict and bounded eviction, per-key flood
limits and bounded key tracking, Sybil rejection of unpinned keys, and
corroboration bounds (capped score, fresh < mature, replay idempotent). Run
with `./scripts/check`.
