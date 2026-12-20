# 0013 — BLE pairing and ownership by physical confirmation

Status: Accepted (direction); pair exchange made authenticated by ADR 0014 after the 20 Dec 2026 adversarial review; physical button wiring and MITM validation open
Date: 20 December 2026

## Context and evidence

Requirement D07 (MUST) requires BLE pairing/configuration that preserves basic
operation and privacy, with authenticated control and no compulsory phone
onboarding. `open-questions.md` flags "pairing UX without a display" as open and
says decisions are recorded in ADRs. `ble-gatt.md` requires tested authenticated
out-of-band provisioning for a no-display product, forbids labelling "Just
Works" MITM-resistant, and requires deliberate physical confirmation while
stationary for ownership/reset.

**FACT (`wawet_sec.py`, ADR 0009):** the event envelope is symmetric
HMAC-SHA256 with a `KeyRegistry` pinning `key_id -> secret` (bounded, with
`retire`/`rotate`). There is no public-key path.

**FACT (bench, 19–20 December 2026):** the BLE control channel is proven
board-to-board and phone-as-central (command op `0x01` -> result op `0x80`). An
authenticated control transport exists; the ownership/provisioning model was
deferred and is what this ADR resolves.

**FACT (bench, 20 December 2026):** the BLE pairing flow is proven board-to-board
with `test_ble_pairing_periph.py` / `test_ble_pairing_central.py`: a central
(phone role) sends the 48-byte owner credential as a fragmented write the
peripheral reassembles, pins the key into the `KeyRegistry`, and opens it as the
active session (result status `0x00`). The proof simulated the button
(`open_window` at startup); the physical GPIO button and adversarial MITM
testing remain.

**FACT (bench, 20 December 2026):** the three D07 pairing rejection paths are
proven board-to-board with `test_ble_pairing_neg_periph.py` /
`test_ble_pairing_neg_central.py`: pairing outside the window is rejected
(status `0x01`), pairing with the trusted list full is rejected (`0x02`), and a
malformed short pair frame is rejected (`0x03`). The negative peripheral starts
with the window closed and a test-prep command (op `0x10`) opens it and fills
the list, so one central run walks all four command/result steps
(`NEG_DONE all_ok True`).

**FACT (MVP decision, 19 December 2026):** Drives use pre-provisioned bench
keys; BLE-native pairing was deferred to this decision.

**DESIGN INPUT (maintainer, 20 December 2026):** the car-stereo session model —
multiple phones may be paired but only one is active at a time, user-selectable,
defaulting to the last connected. On the provisioning mechanism: "Pressing the
button on the device makes sense. Let's not do QRs."

## Decision and scope

The maintainer chose physical-confirmation BLE pairing on the existing symmetric
envelope on 20 December 2026:

- **Pairing requires a deliberate physical button action** on the Drive (opening
  a short pairing window). A phone pairs inside the window and its owner key is
  pinned into the Drive's `KeyRegistry`. MITM resistance comes from physical
  presence plus the deliberate button, **not** from BLE "Just Works", and is a
  design target until bench-proven. The maintainer confirmed (20 Dec 2026) that
  the button press *is* the confirmation — "the button is enough" — so no
  separate stationary/motion check is needed (this refines `ble-gatt.md`'s
  "while stationary" guidance).
- **No QR and no NFC** out-of-band credential (maintainer: "Let's not do
  QRs"). No manufacturing provisioning step.
- **Symmetric keys are kept** — no crypto change. Asymmetric device identity is
  deferred as a future evolution, not adopted.
- **Session model (car-stereo):** the Drive holds a trusted-phone list (the
  `KeyRegistry` holds many keys); one active control session; a paired phone
  that connects becomes active; selection is phone-side (use the app on the
  phone you want); reconnection defaults to the last-active phone.

This ADR records the direction. The pure-Python policy core
(`wawet_pairing.py`: pairing window, key provisioning, session policy) is
implemented and host-tested, and the BLE pairing flow plus its three rejection
paths are bench-proven board-to-board (`test_ble_pairing_periph.py` /
`test_ble_pairing_central.py`, fragmented credential transfer; negative harnesses
for the `0x01`/`0x02`/`0x03` rejections). Physical GPIO button wiring and
adversarial MITM validation remain future work. Design exploration and trade-offs
are in `devices/drive/docs/pairing-ownership.md`.

## Alternatives

Per-unit QR/NFC out-of-band provisioning was rejected by the maintainer (no
QR); it would have given the strongest identity binding but added a
manufacturing provisioning and traceability step (D11/D15). Asymmetric device
identity is deferred, not rejected: it is the cleanest multi-owner model but
needs ECC on MicroPython plus a full crypto re-review, and is not required by a
single-active-owner session model. Cloud/account-mediated ownership is rejected
(conflicts with D02 no-account and the offline-first ethos). BLE "Just Works"
without physical confirmation is rejected (`ble-gatt.md`: not MITM-resistant).

## Consequences and limitations

Lowest-cost path: no new hardware, no manufacturing step, no crypto change
(button + BLE + the existing envelope). The MITM resistance must be **earned by
testing**, not assumed — short physical window, button-bound pairing, phone-side
confirm, plus the D07 permission-denial and disconnect tests. Under symmetric
keys each paired phone holds a shared secret; adding/removing phones pins or
retires registry entries, and key-id hygiene must ensure pairing creates no
globally linkable identity (D09). Handover policy is **confirmed** (maintainer, 20 Dec 2026): a
newly connected paired phone takes over as active (previous dropped, not
queued), consistent with "last connected default". Reset/transfer button UX,
lost-owner recovery (D10) and privacy key rotation remain open. Ownership and
reset stay deliberate physical actions.

## Revisit gate

The 20 Dec 2026 adversarial review triggered this gate and returned
fail_closed (the button-alone premise was not earned against an in-range
attacker); the remediation is ADR 0014, which makes the pair exchange
authenticated (per-window nonce, proof-of-old-secret, authenticated connect).
The BLE pairing flow and its rejection paths are bench-proven; the
physical-confirmation window itself is not yet (the proof simulated the button).
If wiring the physical button shows the window is vulnerable, or the MITM claim
cannot be earned by adversarial testing,
revisit: QR out-of-band returns despite the no-QR preference, or asymmetric
identity if public verification becomes required. If multi-phone management under
symmetric keys proves burdensome, revisit asymmetric identity. Card 16's "prove
pairing + control" is met for the BLE flow; physical-button confirmation stays
open as hardware work.