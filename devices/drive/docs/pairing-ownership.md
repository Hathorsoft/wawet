# Drive BLE pairing & ownership — design options

Status: **Decision made 20 December 2026 — Option A (physical-confirmation BLE
pairing on the symmetric envelope), no QR.** Recorded in ADR 0013
(`docs/architecture/adr/0013-ble-pairing-ownership.md`); the options below are
retained as design history and rationale, not as open questions.

Grounded in product requirement **D07** (and D02/D09/D10/D13), the [BLE GATT
design](ble-gatt.md), and the existing authenticated envelope
(`devices/drive/firmware/wawet_sec.py`). Per [open questions](open-questions.md),
the decision is recorded in the ADR rather than treated as solved here.

## What D07 requires

- **D07 (MUST):** BLE pairing/configuration preserves basic operation and
  privacy. Acceptance evidence: permission-denial/disconnect tests,
  **authenticated control**, bounded frames; **no compulsory phone onboarding**
  for basic use.
- Related: **D02** basic operation without phone/cloud/account/fee; **D09**
  minimal identity/location retention, no routine tracking broadcasts; **D10**
  recoverable firmware and ownership/service lifecycle; **D13** diagnostics
  without silent public identity disclosure.
- `ble-gatt.md` constraints: a no-display product needs tested authenticated
  out-of-band provisioning; do **not** label "Just Works" MITM-resistant;
  require deliberate physical confirmation while stationary for ownership/reset;
  keep secret provisioning material out of public capabilities/diagnostics.
- `open-questions.md`: "pairing UX without a display" and "regional provisioning
  without routine phone dependency" are open engineering questions.

## Current state

- **FACT (`wawet_sec.py`):** the event envelope is **symmetric** — HMAC-SHA256
  over `DOMAIN + key_id + body`; a signing identity is a 16-byte `key_id` plus a
  32-byte `secret`; `KeyRegistry` pins `key_id -> secret` (bounded, with
  `retire`/`rotate`). Verification = look up the secret, recompute, constant-time
  compare. There is no public-key path today.
- **FACT (MVP decision, 19 Dec 2026):** each Drive uses **pre-provisioned bench
  keys**; command authentication rides the signed envelope, not BLE-native
  pairing. BLE pairing/ownership was deferred — this document is that deferred work.
- **FACT (bench, 19–20 Dec 2026):** the BLE control channel is proven
  board-to-board **and** phone-as-central (command op `0x01` -> result op `0x80`,
  notify + read). An authenticated *control transport* exists; what is missing is
  the *ownership/provisioning* model and production key establishment.
- **ASSUMPTION:** "ownership" = the person(s) authorised to configure/control the
  Drive and to initiate ownership/reset. Basic reporting (D02) must keep working
  with no phone at all.

## Constraints that shape the options

1. **No display** on the Drive -> confirmation must be physical (button) or
   out-of-band (QR/NFC), never an on-screen code comparison.
2. **MITM resistance** is required for ownership; BLE "Just Works" is not enough.
3. **Dependency-free / MicroPython** -> today's crypto is hand-rolled symmetric
   HMAC; an asymmetric path needs a device-side ECC library (allowed via `mip`,
   but adds footprint and a heavy review burden).
4. **Cost (D11)** -> avoid new hardware (NFC) or heavy manufacturing steps.
5. **Privacy (D09)** -> pairing must not create a routinely trackable or globally
   linkable identity.
6. **D02** -> pairing is for configuration/ownership only; basic reporting never
   requires it.

## Session & device model (maintainer direction, 20 Dec 2026)

**DESIGN INPUT (maintainer):** the car-stereo model. Multiple people can drive
the same car, so **multiple phones may be paired/trusted**, but **only one is
active/connected at a time**. The owner can **choose which paired phone is
active**, and the default is to **reconnect to the last active phone unless told
otherwise** — like a car stereo that pairs several phones and defaults to the
last one used.

**How it maps — a session/policy layer on top of the pairing choice, not a new
crypto model:**
- **Trusted device list:** the Drive keeps its authorized phones. The existing
  `KeyRegistry` already holds many keys, so multiple paired phones fit **without
  a crypto change** (Option A). Option C's public keys would make adding/removing
  phones cleaner, but that is the heavier path.
- **Single active session:** a BLE peripheral naturally serves one control
  connection, so a paired phone that connects **becomes the active one**.
- **Selection is phone-side:** with no display on the Drive, "choose which
  device" means *use the app on the phone you want active*; connecting a
  different paired phone switches the active one.
- **Last-active default:** reconnection prefers the last active phone (the app
  auto-reconnects; the Drive accepts any paired phone and defaults to the last).

**PROPOSED session defaults (for confirmation):** a newly connected paired phone
**takes over** as active (the previous one is dropped, not queued); ownership
transfer and factory reset stay deliberate physical actions. If you would rather
*reject* a second phone while one is active, say so.

## Options

### Option A — Physical-confirmation BLE pairing (symmetric; extends the proven model)

**Mechanism.** The owner opens a **pairing window** on the Drive with a deliberate
physical action (hold a tactile button while stationary). Inside the short window
the phone pairs over BLE and provisions an **owner key** into the Drive's
`KeyRegistry` (and/or the Drive's key is provisioned to the phone). The button
action bounds the window, so pairing requires **physical presence + deliberate
intent**. Ownership/reset/transfer = re-confirm physically -> retire the old owner
key, pin the new one. Factory reset = sustained button hold.

- **MITM:** an attacker cannot pair remotely — they must be physically at the
  Drive and act on its button during the window. Residual risk: the BLE exchange
  inside the window must be authenticated/bound (phone-side confirm, short window,
  optional LED presence cue) so a nearby attacker cannot inject; this must be
  tested, not assumed.
- **Ownership lifecycle:** pin/retire owner keys in the registry; transfer and
  reset via physical confirmation. Fits the existing `KeyRegistry` with **no
  crypto change**.
- **Cost/complexity:** lowest — reuses button + BLE + the symmetric envelope; no
  new hardware, no manufacturing step.
- **Fit:** highest — extends `wawet_sec` and the proven BLE control channel;
  matches `ble-gatt.md`'s "deliberate physical confirmation while stationary".
- **Pros:** fastest to a viable product; no new dependencies/hardware;
  MITM-resistant via physical presence.
- **Cons:** multi-phone ownership means sharing owner secrets (symmetric); the
  MITM claim depends on careful window/binding design; "who may pair" policy
  needs defining.

### Option B — Out-of-band provisioning via per-unit QR (or NFC) + physical confirmation

**Mechanism.** Each unit carries a unique **provisioning credential** as a printed
QR (cheap) or NFC tag (costlier): e.g. unit id plus a per-unit secret/public key.
The owner's phone reads it (**physical access = authentication**, the Matter-style
commissioning model), binding the phone to *this* unit; a button confirmation may
still authorise the specific pairing. The owner relationship is then provisioned
as in Option A.

- **MITM:** strongest of the set — reading the credential requires **physical
  access to the unit**; a remote attacker cannot. Proven commissioning model.
- **Ownership lifecycle:** same pin/retire/transfer/reset as A; the QR anchors
  identity binding at first setup.
- **Cost/complexity:** a QR label is ~free (printed at manufacture) but adds a
  **manufacturing provisioning + traceability step (D15)** and the credential must
  be unique per unit. NFC adds BOM cost (D11 tension).
- **Fit:** medium — adds a manufacturing step; QR is cheap but needs discipline.
- **Pros:** strongest MITM/identity binding; standard, well-understood UX.
- **Cons:** manufacturing must issue and track unique credentials; a copied/worn
  label is equivalent to physical access; NFC (if chosen) adds cost.

### Option C — Asymmetric device identity (public-key ownership)

**Mechanism.** The Drive holds a **device identity keypair** (factory-provisioned
or generated at first boot); its public key is the device identity (pinned via QR
or a factory registry). Owners are **owner keypairs**; pairing provisions the
owner's *public* key into the Drive's trust set. Commands/results are signed by
the owner key, events by the device key. Transfer = retire the old owner public
key, pin the new one (no secret sharing).

- **MITM:** public keys need no secret distribution; identity binding via QR
  (out-of-band) or factory pinning -> strong.
- **Ownership lifecycle:** cleanest — owner keys are public; pin/retire/transfer
  are trivial and scale to multiple owners.
- **Cost/complexity:** **highest** — needs ECC (Ed25519/ECDSA) on MicroPython.
  The dependency-free rule allows a device-side `mip` library, but it adds
  footprint plus a significant crypto re-implementation/review burden on top of
  the proven symmetric envelope.
- **Fit:** lowest near-term — departs from the proven symmetric `wawet_sec`.
- **Pros:** cleanest, most standard ownership model; no secret distribution;
  multi-owner friendly.
- **Cons:** ECC lift in MicroPython; re-review of the whole auth path;
  footprint/cost; overkill if ownership stays single-owner.

*(Considered and set aside: cloud/account-mediated ownership — conflicts with D02
(no account) and the offline-first, no-recurring-fee ethos. It may merit a narrow
complementary role for recovery/transfer later, but not as the primary path.)*

## Comparison

| Axis | A: physical BLE (symmetric) | B: QR/NFC out-of-band | C: asymmetric identity |
| --- | --- | --- | --- |
| Speed to viable product | **Fastest** | Medium | Slowest |
| MITM / identity strength | Strong *if* window is designed + tested | **Strongest** (physical OOB) | Strong (OOB-pinned) |
| Ownership cleanliness | Good (secret sharing for multi-owner) | Good | **Cleanest** (public keys) |
| New hardware / mfg step | **None** | QR label step (NFC costly) | None (but ECC lift) |
| Fit with proven crypto | **No change** | No change | New ECC path + review |

## Recommendation (proposal — for reaction)

**Start with Option A** — physical-confirmation BLE pairing on the existing
symmetric envelope — as the fastest path that satisfies D07 with no new
hardware or dependencies, and **design it so the MITM claim is earned by testing**
(short physical window, button-bound pairing, phone-side confirm, plus the D07
permission-denial/disconnect tests). **Treat Option B's QR as the hardening /
commercial upgrade** if manufacturing can issue unique per-unit credentials
(strongest identity binding). **Keep Option C** as a possible later evolution only
if multi-owner or publicly verifiable identity becomes a requirement — it is the
heaviest lift and not needed for a single-owner MVP.

## Open questions for the maintainer

1. ~~**Ownership scope:** single owner per Drive, or multiple owners/phones?~~
   **ANSWERED (maintainer, 20 Dec 2026):** multiple phones may be paired, but
   only one is active at a time (car-stereo model — see the session model above).
   Multiple phones fit the registry under Option A; this does not force Option C.
2. **MITM bar:** is "physical presence + deliberate button" sufficient, or do you
   want an out-of-band credential (QR) as well?
3. **Manufacturing:** can production issue and track a unique per-unit
   provisioning credential (QR) cheaply (D11/D15)?
4. **Reset/transfer UX:** what physical action sequence for factory reset vs
   ownership transfer (button-hold durations / multi-press)?
5. **Privacy:** confirm pairing creates no globally linkable identity (D09) —
   key-id hygiene / rotation.
6. **Recovery:** what is the lost-owner recovery path (D10) — physical reset only,
   or a manufacturer/service route?