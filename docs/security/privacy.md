# Privacy design and retention review

Status: design review for task 15. Research software, not a navigation or
emergency service. This review defines the wire and link-correlation position,
the actual erasure and retention schedule, consent and participant-data
handling, and records the privacy threat-review findings. No real participant
trial has been run and no privacy/data-protection assessment has been
completed; the sections below are the definitions such an assessment would
evaluate. No security or privacy mechanism is described as implemented unless
it is cited to the reference code.

## Design decision

**DESIGN DECISION:** transmit reports rather than periodic vehicle tracking.
Experimental v1 carries an event-specific ID, report location, affected heading,
creation time, TTL and radius; no VIN, plate, account or persistent source ID.
The local identity token stays outside the wire frame. This minimises data but
is not anonymity: observers can correlate radio fingerprints, timing, position,
IP addresses and repeated behaviour.

The location of an observed hazard may differ from the reporter's location.
Protocol accuracy/source fields are not implemented; do not promise lane-level
location. Pseudonym rotation should be tested against linkability, path
discovery cost and reputation. Reticulum encryption can protect intended
recipient traffic, but cannot make an intentionally public hazard private from
its recipients.

## Wire and link-correlation review

The v1 frame ([road-event-v1.md](../../protocol/road-event-v1.md)) and the v2
authenticated frame ([road-event-v2.md](../../protocol/road-event-v2.md)) carry
exactly the fields below. The 16-byte local `Identity` token in `wawet.vehicle`
never leaves the device, so it is not a wire field.

Linkability is the ability to connect two or more observations to the same
reporter. The per-field position is:

| Wire field | v1 | v2 | Linkable to a reporter? | Rationale |
| --- | --- | --- | --- | --- |
| `event_id` (16 B) | yes | yes | No - one-shot pseudonym | Fresh random value per event, not repeated |
| `category` (1 B) | yes | yes | Weak | Coarse class shared by many reporters |
| `latitude_e5`, `longitude_e5` (8 B) | yes | yes | Yes, with time | Position plus creation time is the main tuple |
| `heading_cdeg` (2 B) | yes | yes | Weak | Coarse direction, shared by many |
| `created_at` (4 B) | yes | yes | Yes, with position | Timestamp aligns positions over time |
| `ttl_seconds`, `radius_m` (4 B) | yes | yes | No | Policy parameters, not identity |
| `key_id` (16 B) | - | yes | Yes - repeating | A pinned key repeats across events |

**Finding P1 (linkability).** `event_id` is a one-shot pseudonym and is not
correlatable across events. The primary linkable tuple is position plus
`created_at`: an observer who sees one reporter's location at several times can
reconstruct a path. The v2 `key_id` strengthens this: a pinned key repeats
across events, so it is a deliberately recurring identifier. This is inherent to
a location-reporting system and is addressed by the retention and consent
controls below, not by the wire format alone.

**Finding P2 (off-wire correlation).** The wire frame is not the only channel.
Radio/RF fingerprints, transmit timing, IP behind a gateway and repeated
behaviour are off-wire correlation signals that the v2 envelope does not reduce.
See "Tracking" in [threat-model.md](threat-model.md).

## Erasure and retention schedule

The reference implementation is memory-only. The actual schedule is:

1. **TTL-based expiry.** An event is held from receipt until
   `created_at + ttl_seconds`, then expired. `RoadEvent.expired` enforces the
   bound and `wawet.vehicle` `prune()` drops expired events on every `receive`
   and `alerts` access.
2. **Bounded store.** The per-vehicle store is capped at 1024 events
   (`Vehicle.capacity`). When full, new reports are dropped (`capacity_dropped`
   counter); the active set is not evicted to make room.
3. **On-access erasure.** Erasure is triggered by access. A receiver that is not
   accessed after expiry may still hold expired events until its next access.
   **No background or scheduled erasure service exists in the reference code.**
4. **No non-volatile persistence.** The store is an in-memory `OrderedDict`; the
   reference path performs no disk, database or file I/O. On power-loss or
   process exit the store is lost, which is the intended erasure behaviour.
5. **Close erasure.** `Vehicle.close()` clears the store and releases the
   transport. Reclamation is by standard `del`/`clear()`; explicit zero-fill of
   the backing memory is a production-hardening step, not a research-scope
   requirement.

**Finding P3 (dormant retention).** Because erasure is on-access, a dormant
receiver can hold expired events until the next access. Production firmware must
add scheduled (background) expiry and explicit power-loss handling; the
reference implementation has no such service. This is a stated gap, not a claim
that scheduled erasure is present.

**Finding P4 (remote erasure).** Data already received and held by a third
party's device cannot be remotely erased. The TTL bounds how long an event is
*relevant*, not how long a stranger may keep a copy. Wawet reports are
intended-broadcast (public); a third-party copy is outside the system's control
by design.

Evidence: `packages/wawet/vehicle.py` (`prune`, `capacity`, `close`),
`packages/wawet/protocol.py` (`RoadEvent.expired`), and the "retention pressure"
and "expired retention" scenarios in `packages/wawet/scenarios.py`, exercised by
`tests/test_scenarios.py`.

## Consent and participant-data handling

The reference software is research-only; **no production consent flow exists**.
The model below is what a real participant trial would have to implement, and it
defines the scope of the privacy/data-protection assessment required before one.

**Consent model (required for a trial).**

- Opt-in, explicit, per purpose (hazard reporting vs. telemetry).
- Firmware telemetry is opt-in; basic operation must survive refusal.
- Dictation and local maps stay on the phone; raw speech is never silently
  uploaded; the phone fails offline gracefully.
- Consent is revocable: a participant can opt out and request erasure of the
  reports they contributed.
- Fleet products must not inherit consumer location permissions implicitly.

**What is collected (participant data).**

- Event-specific location reports: position, category, heading, time, TTL,
  radius. No VIN, plate, account or persistent source ID on the wire.
- The 16-byte local `Identity` token stays on-device and is not transmitted.
- Any future logging reports aggregate counters only, without location or
  pseudonym labels; packet capture requires explicit research consent and a
  retention plan.

**Participant rights (required for a trial).**

- Access: a participant can learn what their device reported.
- Erasure: a participant can request erasure of their contributed reports from
  operator records, bounded by the TTL and no-persistence design above.
- Portability: reports are plain frames a participant can export.
- Non-discrimination: opting out must not disable basic hazard reception.

**Data-protection assessment scope (required before any trial).**

- Lawful basis and consent validity in the participant's jurisdiction.
- Data-minimisation review of the v1/v2 wire fields.
- Retention and erasure verification of the schedule above on a real device.
- Measured (not assumed) correlation and linkability (P1/P2).
- Third-party copy and remote-erasure limits (P4).
- Incident and breach notification path.

A privacy/data-protection assessment is required before real participant trials;
none has been completed for this review.

**OPEN QUESTION.** anonymity, reputation and abuse prevention conflict. A new
key must not count as an independent confirmation. Avoid central mandatory
accounts as a shortcut; test local trust and corroboration, acknowledging
limits.

## Privacy threat-review findings

Recorded privacy-specific findings. Each is a design position, not a measured
security guarantee. The security-side model is in
[threat-model.md](threat-model.md) and the v2 control set is in
[ADR 0009](../architecture/adr/0009-authenticated-envelope.md).

| ID | Finding | Design position | Mitigation | Evidence / status |
| --- | --- | --- | --- | --- |
| P1 | Position plus time is the main linkable tuple; v2 `key_id` repeats | inherent to location reporting | retention + consent controls; no persistent wire source ID | `protocol.py`, `security.py` |
| P2 | Off-wire correlation (RF, timing, IP, behaviour) is not reduced by the wire format | out of wire scope | RF/IP metadata protection is a production requirement | `threat-model.md` "Tracking" |
| P3 | Erasure is on-access; a dormant receiver can hold expired events | stated gap | production needs scheduled expiry + power-loss handling | `vehicle.py` `prune` |
| P4 | A third party's received copy cannot be remotely erased | intended-broadcast design | TTL bounds relevance, not third-party copies | design constraint |

**Status.** P1-P4 are recorded design positions. No measured linkability,
power-loss or erasure verification has been performed on a real device; that is
part of the required data-protection assessment and the public-pilot gate. This
review does not assert that any protection is implemented beyond the reference
memory-only store cited above.
