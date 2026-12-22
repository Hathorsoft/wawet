# 0014 — Authenticated BLE pairing exchange

Status: Accepted (direction); implemented, host-tested and bench-proven 20 Dec 2026; round-2 re-review confirmed F-01/F-02/F-03 closed and fixed R2-02; R2-01 (cleartext secret) resolved 21 Dec 2026 with a BLE LE Secure Connections encryption gate, bench-proven both ways; round-3 review (21 Dec 2026) independently verified R2-01 closed and fixed the R3-01 reassembly DoS, but returned fail_closed with R3-03 and R3-04 open; R3-03 resolved 21 Dec 2026 (commit `be4c197`): both harnesses force authenticated LE-SC numeric comparison (`io=1`, `mitm=True`, never `io=3`) and the gate requires an encrypted AND authenticated link (`0x06` refuses a Just-Works downgrade); bench-proven end-to-end with a real phone as central - matching session numbers 936129 on both sides, enc=1 auth=1, `PERIPH_PAIRED` status `0x00`; R3-04's phone-side owner confirmation demonstrated by the maintainer's deliberate Pair tap; R3-04's Drive-side confirmation implemented (commit `6530df5`): the harness shows the LE-SC session number on the onboard SSD1306 OLED and the PRG button (GPIO0) gates `gap_passkey` plus a single-use `owner_confirmed` flag passed to `pair()`, so a trusted-list add requires the owner's confirmation action rather than merely an open window; driver bench-verified at the radio level on 21 Dec 2026 (a button press gated `gap_passkey`, the OLED and phone showed the same numeric-comparison number, and the link reached `enc=1 auth=1` / `BOND_BONDED`; that run paired through Android settings, so the combined probe-app pair-command run remains optional next evidence); bonding key persistence now has a host-tested seam (`wawet_store.py`, 22 Dec 2026: plaintext snapshot/restore of pairing state + secrets - the accepted MVP tradeoff) with board wiring deferred to the production BLE app, so integrity-protected NVS and the R3-07/08/09 wire design (options drafted in `ble-wire-contracts-options.md`) remain open
Date: 20 December 2026

## Context and evidence

ADR 0013 established physical-confirmation BLE pairing (button-gated window,
car-stereo session model, symmetric keys, no QR). An independent adversarial
review of the first implementation (20 December 2026, fresh context,
hostile-outsider posture) returned **fail_closed** with one critical and two high
findings against the pairing/session-ownership flow:

- **F-01 (critical) — in-window identity takeover.** `pair()` treated
  re-provisioning an existing `key_id` as legitimate and `KeyRegistry.pin`
  silently overwrote the secret. Because `key_id` is public (cleartext in every
  signed v2 frame), any in-range central during *any* open window could overwrite
  any trusted phone's secret and take its active session, locking the victim out.
  The button premise ("the button is enough") was not earned against an in-range
  attacker.
- **F-02 (high) — static replayable credential.** The 48-byte pair credential
  (key_id + secret) had no freshness binding and travelled cleartext; a captured
  credential replayed in a later window re-paired.
- **F-03 (high) — unauthenticated connect.** `connect(key_id)` checked only list
  membership — no secret, signature or challenge — so any observer who had seen
  one `key_id` could hijack the active session. Not remotely exploitable in the
  bench stubs (which never exposed a standalone connect op), but the car-stereo
  model implies a future reconnect path.

Lower findings: F-04 (a backward clock jump extends an open window — the wall
clock is phone-settable), F-05 (`pair` accepted all-zero / low-entropy
credentials), F-06 (D09 persistent linkable identity — a pre-release maintainer
decision), F-07 (a committed test harness exposed a remote unauthenticated
window-opener, op `0x10`), F-08 (`unpair` was not a durable exclusion — a removed
phone could re-admit itself), F-09 (rejection codes formed a status oracle).

**FACT (host tests, 20 Dec 2026):** the remediation is pinned by
`tests/test_wawet_pairing.py` (50 tests: 42 pinning the remediation - one
regression test per remediated finding (F-01/F-02/F-03/F-05/F-08) plus the round-2
R2-02 proof-binding pin - and 8 for the numeric-comparison derivation below).

**FACT (bench, 20 Dec 2026):** the authenticated flow is proven board-to-board.
Positive: the central reads the window nonce from the Drive, sends the 56-byte
nonce-bound credential, and the peripheral pins the key and activates it
(`PERIPH_PAIRED … active True`, result status `0x00`). Negative: window-closed
(`0x01`), prep (`0x00`), **stale-nonce rejection (`0x04`)** and bad-frame (`0x03`)
all pass (`NEG_DONE all_ok True`). A MicroPython incompatibility surfaced by the
first hardware run (`bytes.count(int)` in the entropy floor) was fixed and
re-verified.

**FACT (bench, 21 Dec 2026): R2-01 (cleartext pair secret) is closed by BLE LE
Secure Connections encryption gating.** The Drive tracks link-encryption state and
refuses any cleartext pair frame with a new status `0x05` (not encrypted); the
central pairs before any GATT traffic, so the secret only ever rides the ciphertext.
Bench-proven both ways: encrypted link -> pair succeeds (`PERIPH_PAIRED … active
True`, status `0x00`); cleartext link -> pair rejected (`PERIPH_PAIR_REJECTED
link_not_encrypted`, status `0x05`, `BLE_ENC_NEG_EXIT 0`). Bench uses Just Works
(board-to-board numeric comparison is blocked by a central-role PASSKEY quirk); the
product Drive pairs with the phone via authenticated numeric comparison.

**DESIGN INPUT (maintainer, 20 Dec 2026):** numeric-comparison confirmation — the
Drive (the Heltec board has an onboard SSD1306 OLED) and the phone display the
same short number derived from the exchange and the owner confirms they match, as
car stereos do. This is the intended human-confirmed channel check to layer on top
of the protocol binding. Its display-independent derivation
(`confirmation_number`: a domain-separated HMAC over the shared secret and the
window nonce, reduced to a 6-digit number) is now implemented and host-tested in
`wawet_pairing`; what remains is the display integration (Drive OLED + phone) and
flow wiring, which forces one hardware decision (whether the production Drive
keeps a display).

## Decision

Make the BLE pair exchange **authenticated**, on the existing symmetric envelope
and with **no new dependencies** — every HMAC/nonce construction rides
`wawet_sec`'s stdlib crypto:

- **Per-window nonce (freshness).** `open_window()` issues fresh `os.urandom`
  randomness and the Drive exposes it on a readable Nonce characteristic; a pair
  frame must carry the current nonce, so a credential captured from an earlier
  window cannot replay (closes F-02).
- **Proof-of-old-secret for re-provision.** Re-pairing an existing `key_id`
  requires `HMAC(old_secret, PAIR_DOMAIN + nonce + key_id + new_secret)`, so an
  attacker who only knows the public `key_id` cannot hijack a trusted identity
  (closes F-01), and binding the `key_id` + new secret commits the proof to that
  exact re-provision so a MITM cannot swap in a different secret under a captured
  proof (closes round-2 R2-02). A legitimate owner who still holds the old secret
  can refresh it.
- **Authenticated connect.** Claiming the active session requires a Drive-issued
  single-use challenge answered with `HMAC(secret, CONNECT_DOMAIN + challenge)`;
  possession of the public `key_id` is not identity, and a captured
  (challenge, proof) pair cannot replay (closes F-03).
- **Credential size + entropy floor.** `pair()` rejects wrong-length `key_id` /
  `secret` and degenerate all-equal-byte secrets (closes F-05).
- **Durable unpair tombstones.** `unpair()` tombstones the `key_id` and `pair()`
  refuses a tombstoned id in any later window, so a removed or stolen phone cannot
  re-admit itself (closes F-08).
- **Domain separation.** Pairing and connect proofs use distinct domain separators
  (`wawet.pair.proof/v1`, `wawet.connect.proof/v1`), so a pairing proof can never
  be reused as a connect proof.

The pair frame body grows from 48 to 56 bytes (key_id + secret + nonce) and a new
status `0x04` (pair rejected) covers the auth rejections; `ble-gatt.md` and the
bench harnesses were updated to match.

**Deliberately not done here (recorded, not skipped):**

- The window deadline still uses the injected `clock`; production must inject a
  **monotonic** source (F-04 is a wiring requirement).
- **BLE link-layer encryption now gates pairing (round-2 R2-01, resolved 21 Dec
  2026); bonding key persistence remains.** The Drive requires an LE Secure
  Connections encrypted link before it accepts a pair command: it tracks encryption
  state and refuses a cleartext pair frame with a new status `0x05`, and the central
  pairs before any GATT traffic so the secret only ever rides the ciphertext.
  Bench-proven both ways (encrypted -> paired `0x00`; cleartext -> rejected `0x05`),
  closing R2-01's passive-capture exposure. Bonded-key persistence now has a
  host-tested seam (`wawet_store.py`: snapshot/restore of pairing state + secrets);
  what remains is wiring a board `FileStore` into the production app so keys
  survive a power cycle, and integrity-protecting the store (it is plaintext on
  flash - the accepted MVP tradeoff).
- The remote window-opener (op `0x10`) exists **only** in the committed test
  harness and must never reach a production build (F-07).
- Numeric-comparison confirmation (the maintainer design input above): the
  derivation (`confirmation_number`) is implemented and host-tested; display
  integration and flow wiring remain and require the Drive display decision.
  **Round-3 correction (R3-03):** the app-secret-derived `confirmation_number`
  detects credential *substitution* but NOT a transparent *relay* MITM - a MITM
  forwarding the frame unchanged leaves both sides computing the same number from
  the same secret, so the owner's comparison passes while the MITM holds the
  secret. **Resolved 21 Dec 2026 (commit `be4c197`):** the pairing layer now uses
  BLE-native numeric comparison bound to the LE-SC session - both harnesses force
  `io=1`/`mitm=True` (never `io=3`), print the stack-derived session number and
  confirm it, and the gate requires an encrypted AND authenticated link (new
  status `0x06` refuses a Just-Works downgrade). Bench-proven end-to-end with a
  real phone as central: Android ran native numeric comparison, the number 936129
  matched on both sides, the link reached enc=1 auth=1, and the pair frame
  completed to `PERIPH_PAIRED` (result `0x00`). A transparent relay cannot
  reproduce this - it would have to complete LE-SC itself and would present a
  DIFFERENT session number than the owner's devices. Drive-side confirmation is
  implemented (21 Dec 2026, commit `6530df5`): the harness shows the session
  number on the onboard SSD1306 OLED (`wawet_display.py`) and the PRG button
  (GPIO0) gates `gap_passkey` plus a single-use `owner_confirmed` flag passed
  to `pair()`. Bench-verified at the radio level on 21 Dec 2026 (button press gated `gap_passkey`, matching numeric-comparison number on OLED and phone, `enc=1 auth=1` / `BOND_BONDED`); the combined probe-app pair-command run remains optional next evidence.
- D09 (persistent linkable `key_id`) remains a pre-release maintainer decision
  (F-06); key-id hygiene / rotation is open.

## Alternatives

- **Ban re-pair outright** (unpair-then-pair only) instead of
  proof-of-old-secret: simpler and also closes F-01, but it removes the
  legitimate "refresh my secret" capability and forces a re-added phone to use a
  new identity. Proof-of-old-secret was chosen because it preserves refresh while
  still defeating the hijack.
- **Asymmetric identity (ECC)** would give each phone a verifiable identity
  without a shared secret, but needs ECC on MicroPython plus a full crypto
  re-review (deferred by ADR 0013, not required by the single-active-owner model).
- **QR/NFC out-of-band credential** was rejected by the maintainer (no QR).
- **Numeric comparison as the primary defence** rather than a layer on top: it
  needs a Drive display and a human in the loop for every pairing. Kept as the
  intended confirmation layer, not a replacement for the protocol binding.

## Consequences and limitations

The button+window now bounds *opportunity* and the authenticated exchange bounds
*identity*: an in-range attacker without the victim's secret can neither replay a
captured credential nor overwrite a trusted identity nor claim a session. That
bound holds only while the secret stays secret - the pair frame now rides an
LE Secure Connections encrypted link (R2-01 resolved 21 Dec 2026), so a passive
in-range observer no longer captures the secret in cleartext and a cleartext pair
attempt is refused (`0x05`); bonding key persistence now has a host-tested seam (`wawet_store.py`), with board wiring + integrity protection remaining. The MITM
resistance is stronger but still must be **earned by testing** — the Drive-side
button + OLED confirmation is now wired (commit `6530df5`: the number shows on
the SSD1306 and the PRG button gates `gap_passkey` plus a single-use
`owner_confirmed` flag) and bench-verified at the radio level on 21 December
2026 (a button press gated `gap_passkey`, the OLED and phone showed the same
numeric-comparison number, and the link reached `enc=1 auth=1` / `BOND_BONDED`);
the combined probe-app pair-command run remains optional next evidence, so
ADR 0013's "earned not assumed" bar is met at the radio level. No new dependencies and
no crypto change beyond HMAC constructions on the existing envelope. The wire
protocol changed (56-byte frame, Nonce characteristic, statuses `0x04` pair-rejected
and `0x05` not-encrypted), so
`ble-gatt.md` and the bench harnesses were updated to match. Key-id hygiene / D09
linkability and lost-owner recovery (D10) remain open.

## Revisit gate

**Triggered 20 Dec 2026:** the round-2 adversarial re-review returned
fail_closed. It confirmed F-01/F-02/F-03 CLOSED and fixed-forward R2-02 (re-pair
proof binding, done here); its headline is R2-01 (high): the cleartext pair secret
is exposed to passive in-range capture during any window, which nonce/proof
binding does not defend against. Disposition: make BLE link-layer
encryption/bonding for the pairing GATT **blocking before field deployment**, or
have the maintainer explicitly accept the residual - numeric comparison alone does
not close R2-01. The other round-2 findings are low/info residuals (wall-clock
injection R2-04, test-harness window-opener R2-05, status oracle R2-06, registry
rotate/pin seams R2-03/R2-07, rotation-rate R2-08) or the known pre-release D09
call (R2-09). The D09 key-hygiene decision must be made before any release that
pairs more than one Drive per phone.

**Resolved 21 Dec 2026:** R2-01's headline (cleartext pair secret) is closed by BLE
LE Secure Connections encryption gating - the Drive refuses a cleartext pair frame
(`0x05`), bench-proven both ways - so the blocking condition for cleartext capture
is met. Remaining before field deployment: board wiring of the persistence seam
(the `wawet_store.py` seam is built + host-tested) plus its integrity protection,
physical button wiring, numeric-comparison display integration, plus the low/info
residuals (R2-03..R2-08) and the D09 call (R2-09).

**Round-3 review 21 Dec 2026:** an independent adversarial re-review (fresh
context) returned **fail_closed**. It independently reproduced both R2-01 bench
proofs on the physical boards and found **no gate bypass for passive capture** -
R2-01 is verified closed, as are F-01/F-02. The fail_closed is driven by new
findings beyond R2-01. **R3-01 (high)** - pair-reassembly memory/bounds DoS: the
inline reassembly allocated an uncapped attacker-controlled `total_len` (up to
64 KB), grew the buffer past its allocation on oversized fragments, and had no
timeout/replay/disconnect-clear, reachable over a Just Works encrypted link (link
layer pairing needs no button). **Fixed 21 Dec 2026 (commit `2dc96e3`):** a
host-tested `PairReassembler` contract core now enforces the `ble-gatt.md` bounds
(cap 512 before allocating, bounded fragments, contiguous offsets, version check,
5 s timeout, completed-`req_id` replay rejection, disconnect/error clear); the
peripheral was rewired onto it; encryption + reassembly state reset on
connect/disconnect (R3-02/R3-05); and the encryption gate moved ahead of op
dispatch so every Command write requires an encrypted link and unknown ops are
rejected, not acked (R3-06) - pinned by 16 host tests and bench-verified both ways.
**Resolved 21 Dec 2026 (commit `be4c197`): R3-03 (high)** - both harnesses force
authenticated LE-SC numeric comparison (`io=1`, `mitm=True`, never `io=3`), the
gate requires an encrypted AND authenticated link (`0x06` refuses a Just-Works
downgrade), and the confirmation is BLE-native and bound to the LE-SC session;
bench-proven end-to-end with a real phone as central (matching number 936129 on
both sides, enc=1 auth=1, `PERIPH_PAIRED` status `0x00`); cleartext rejection
(`0x05`) re-verified under the new gate. Board-to-board NC remains blocked by the
central-role quirk (a board central never receives the passkey prompt) - the
phone is the product central, so the bench now proves the product path.
R3-04's Drive-side confirmation is implemented (21 Dec 2026, commit `6530df5`):
`pair()` now requires a single-use `owner_confirmed` flag that the harness sets
only from the PRG button (GPIO0) pressed while the LE-SC session number shows on
the onboard SSD1306 OLED - the trusted-list add now requires the owner's
confirmation action, not merely an open window; the phone-side confirmation
remains demonstrated (the maintainer's deliberate Pair tap on the matching
number). The driver is now **bench-verified at the radio level** (21 December 2026: a
PRG-button press gated `gap_passkey`, the OLED and phone showed the same
numeric-comparison number 850301, and the link reached `enc=1 auth=1` /
`BOND_BONDED`; that run paired through Android settings, so the combined
probe-app pair-command run remains optional next evidence). Still open and blocking field deployment: integrity-protected NVS
bonding (the `wawet_store.py` persistence seam is built + host-tested, but the
board store is not yet wired and is plaintext, so a live board still holds
tombstones and keys in RAM and a stolen phone re-admits after reboot), the
R3-07/08/09 wire design (options drafted in `ble-wire-contracts-options.md`) and
the D09 call. A field-deployment
re-review should follow once NVS bonding is wired (R3-04's radio-level bench
verification is complete on 21 December 2026; the combined probe-app run is
optional).