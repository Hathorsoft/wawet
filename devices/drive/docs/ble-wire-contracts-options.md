# BLE wire contracts — open design decisions (options)

Status: **PROPOSAL — awaiting maintainer decision (22 December 2026).** This lays
the remaining BLE control-channel wire contracts out as options with tradeoffs and
a recommendation each. Nothing here is decided or implemented; the maintainer
reacts, then the chosen contracts land in `ble-gatt.md`, the firmware and the
tests. Grounded in `ble-gatt.md` (framing, op codes, pairing flow) and
`wawet_pairing.py` (the host-tested policy core).

## What is already settled

- **Framing:** 8-byte header (framing version=1, op, request ID u16, total body
  length u16, body offset u16, big endian); fragments fit MTU minus overhead minus
  header; reassembly is one request per connection, total <=512 bytes, contiguous
  offsets, five-second timeout; gaps / replays / version changes are rejected.
- **Ops:** 0x01 read configuration, 0x02 pairing request (56-byte body = key_id 16
  + secret 32 + nonce 8), 0x03 supply fresh location/time (body reserved), 0x04
  submit event envelope (38-byte v1 envelope, specified), 0x05 diagnostics consent
  (reserved), 0x06 firmware-update handoff (reserved), 0x07 stationary config
  change (reserved), 0x80 result (format reserved).
- **Pairing policy (`wawet_pairing.py`, host-tested):** button-gated window +
  fresh nonce; a new key needs no proof; **re-provisioning an existing key_id
  requires proof = HMAC(old_secret, PAIR_DOMAIN + nonce + key_id + new_secret)**;
  **claiming a session requires a Drive-issued single-use challenge + proof =
  HMAC(secret, CONNECT_DOMAIN + challenge)**; unpair tombstones the key_id.
- **Result rejection statuses (pairing):** 0x01 no window, 0x02 list full, 0x03
  bad frame, 0x04 pair rejected, 0x05 not encrypted.
- **Guardrail:** "unsupported commands must be rejected, not guessed."

## Decision 1 — R3-08: how the re-pair proof travels

Re-pairing (refreshing an existing key_id's secret) needs a 32-byte proof of the
old secret. The current op 0x02 body (56 bytes = key_id + secret + nonce) has
**no proof field**, so a re-pair does not fit it today.

- **Option A — single op 0x02, fixed 88-byte body** (key_id 16 + secret 32 +
  nonce 8 + proof 32). New-key pairing sends a zero/ignored proof. Fixed size, one
  op; wastes 32 bytes on new pairing and slightly conflates new vs re-pair.
- **Option B — separate op (e.g. 0x08 "re-pair request")**, body = key_id +
  new_secret + nonce + proof (88 bytes). 0x02 stays new-pair-only (56 bytes).
  Explicit security boundary (re-pair is the sensitive op); adds an op.
- **Option C — single op 0x02, variable body:** key_id + secret + nonce, with the
  proof appended only for a re-pair (56 new / 88 re-pair). The firmware branches
  on body length (or on whether the key_id is already paired). Backward compatible
  (the existing 56-byte new-pair body is unchanged) and wastes no bytes.

**Recommendation: C** — one op, backward compatible, no wasted bytes; the firmware
already knows the paired list, so "is this key_id known?" disambiguates cleanly,
and `pair()` fails closed if a known key arrives without a proof. (B is the
alternative if you prefer the re-pair security boundary as its own op.)

## Decision 2 — R3-09: authenticated connect (session claim) wire protocol

`connect()` needs a Drive-issued single-use challenge plus proof =
HMAC(secret, CONNECT_DOMAIN + challenge). No op carries connect today, and the
challenge needs a delivery path.

- **Option A — dedicated op (e.g. 0x09 "session claim"), two phase:** phone writes
  {key_id} -> Drive issues the challenge and returns it in the result (0x80)
  payload -> phone writes {proof} -> Drive verifies -> active session. Everything
  stays on the command/result channel; no new characteristic. (Depends on the
  Decision 5 result payload.)
- **Option B — challenge on a readable characteristic:** the Drive publishes the
  single-use challenge on a readable char (reuse 1004 Nonce or add 1007); the phone
  reads it and writes the proof via op 0x09 {key_id + proof}. Keeps the result
  status-only; adds a timing subtlety (the phone must read before it is consumed or
  replaced).
- **Option C — fold connect into pairing (0x02 also claims a session):** only
  covers first pairing, not later reconnect/handover. Incomplete.

**Recommendation: A** — a dedicated op with the challenge in the result payload
keeps the GATT surface small and the challenge delivery controlled (single-use,
tied to the request). (B if you would rather keep the result body status-only.)

## Decision 3 — op 0x03: supply fresh location/time body

The phone-location ingest seam (`PhoneLocationProvider.update`) takes lat/lon (e5
degrees) and heading (centi-degrees). The spec calls 0x03 "supply fresh
location/time", so the fix time matters for D03 ageing.

- **Option A — minimal 10 bytes:** lat_e5 i32 + lon_e5 i32 + heading_cdeg u16
  (big endian). Ageing by receive time. Heading sentinel 0xFFFF = none.
- **Option B — 14 bytes (+ fix timestamp):** add fix_ts u32 (unix seconds). The
  Drive ages by **fix age**, not receive time - correct when the phone relays a
  cached/stale fix (D03).
- **Option C — 16 bytes (+ accuracy):** add accuracy u16 (metres). Enables future
  accuracy-aware best-of-both selection. Deferred: comparing GNSS C/N0 against a
  phone accuracy radius has no measured common basis yet (no-fabricated-metric
  rule), so selection stays freshness + preference order for now.

**Recommendation: B** — the timestamp makes D03 ageing honest (a stale cached fix
is withheld, not served as fresh). Accuracy (C) is a documented future refinement
once a common metric exists.

## Decision 4 — ops 0x05–0x07 (diagnostics consent, firmware handoff, stationary config)

- **0x05 diagnostics consent:** simple enough to specify when diagnostics work
  starts - a uint8 consent (0 deny / 1 allow) gating characteristic 1005.
- **0x06 firmware-update handoff:** keep **reserved (rejected)** until the signed,
  resumable, recoverable firmware-transfer design exists (the spec already forbids
  treating a BLE write response as flash authorisation).
- **0x07 stationary config change:** keep **reserved (rejected)** until the
  stationary-config schema is defined.

**Recommendation:** specify 0x05 minimally when needed; keep 0x06/0x07 rejected per
the spec until their designs exist. Do not guess bodies.

## Decision 5 — result (0x80) format

- **Option A — result body = uint8 status + op-specific payload (variable):**
  status 0x00 = success; 0x01–0x05 = the existing pairing rejections; the payload
  carries e.g. the connect challenge (Decision 2A) or diagnostics. Uniform with the
  command framing.
- **Option B — status-only result** (no payload); out-of-band data (challenge) via
  a characteristic.

**Recommendation: A** — uniform, and it supports Decision 2A's challenge-in-result.

## Next steps (after the decisions)

1. Record the chosen contracts in `ble-gatt.md` (op bodies + result format) — the
   spec's reserved sections get filled in.
2. Implement in the production BLE firmware + the `wawet_pairing` wire handlers,
   with host tests (framing, reassembly, rejection, replay) mirroring the existing
   bench proofs.
3. Bench-prove re-pair + connect end to end (needs a flashed board + phone —
   hardware-gated).

No card was closed, no gate flipped, and nothing was implemented by this document —
it exists to put the decisions in front of the maintainer.