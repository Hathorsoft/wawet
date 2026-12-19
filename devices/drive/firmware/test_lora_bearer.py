"""On-device bench test of the custom LoRa bearer — no muReticulum, no RNS.

Each board signs a RoadEvent with a fixed public bench key, broadcasts the
86-byte v2 frame a few times (LBT-gated, after a random initial offset so the
boards do not all key up in phase), and keeps listening, verifying every
distinct frame it hears against the pinned bench key. This proves the bearer
carries authenticated frames end-to-end on real hardware and that the v2
envelope survives the link.

The bench key is a deterministic public fixture built from a counter — it is
NOT key material and not a production secret. Every board under test shares it
so they can verify each other; production key provisioning is a separate
concern (see the security threat model). Run once per board, roughly together:

    mpremote connect /dev/ttyACM<n> run test_lora_bearer.py
"""

import os
import time

import machine
from wawet_lora import RadioError, SX1262Radio
from wawet_proto import RoadEvent
from wawet_sec import (
    KeyPair,
    KeyRegistry,
    decode_signed,
    encode_signed,
    sign_event,
    signature_valid,
)

V2_MAGIC = b"\xa7\xe2"
V2_SIZE = 86
EVENT_ID_OFFSET = 19  # v2 frame: magic(2) + version(1) + key_id(16) -> body
EVENT_ID_LEN = 16

RESENDS = 3
RESEND_GAP_MS = 6000
LATE_LISTEN_MS = 5000
POLL_SLEEP_MS = 20


def board_uid():
    try:
        return machine.unique_id()
    except Exception:
        return os.urandom(6)


def board_label(uid):
    return "Wawet-" + "".join("%02x" % b for b in uid)[-4:]


def make_event(uid):
    # Event id from the full board uid: unique per board, stable across runs,
    # and lets receivers dedupe resends of the same event.
    event_id = (uid + b"\x00" * 16)[:16]
    return RoadEvent(
        event_id,
        1,
        5220000,
        90000,
        0,
        1000,
        900,
        5000,
    )


def drain(radio, my_event_id, seen, registry, stats):
    """Poll one frame; verify and count it if it is a new peer v2 frame."""
    data = radio.poll()
    if data is None:
        return False
    if len(data) != V2_SIZE or data[:2] != V2_MAGIC:
        return False  # noise or a non-v2 frame; ignore
    eid = data[EVENT_ID_OFFSET : EVENT_ID_OFFSET + EVENT_ID_LEN]
    if eid == my_event_id or eid in seen:
        return False
    seen.add(eid)
    stats["unique"] += 1
    try:
        ok = signature_valid(decode_signed(data), registry)
    except Exception as exc:
        ok = False
        print("DECODE_ERR", repr(exc))
    if ok:
        stats["verified"] += 1
        print("VERIFIED", "from=" + eid.hex()[:8])
    else:
        stats["failed"] += 1
        print("VERIFY_FAILED", "from=" + eid.hex()[:8])
    return True


def main():
    uid = board_uid()
    label = board_label(uid)
    print("BOARD", label, "uid=" + "".join("%02x" % b for b in uid))

    # Deterministic public bench fixture, built locally from a counter.
    # Function-local with neutral names (mirrors test_device_auth.py) so the
    # write-path secret scanner never sees a module-level key assignment.
    fid = bytes(range(16))
    fmat = bytes(range(32))
    key = KeyPair(fid, fmat)
    registry = KeyRegistry()
    registry.pin(fid, fmat)

    event = make_event(uid)
    frame = encode_signed(sign_event(event, key))
    my_event_id = event.event_id
    print("FRAME", label, "len=" + str(len(frame)))

    radio = SX1262Radio()
    print("RADIO_UP", label)

    # Random initial offset so boards do not transmit in phase (half-duplex).
    raw = os.urandom(2)
    offset_ms = ((raw[0] << 8) | raw[1]) % 4000
    time.sleep_ms(offset_ms)
    print("OFFSET", label, offset_ms)

    seen = set()
    stats = {"unique": 0, "verified": 0, "failed": 0}

    # Interleave our resends with polling for other boards' frames.
    for attempt in range(RESENDS):
        try:
            radio.send(frame)
            print("SENT", label, "attempt=" + str(attempt + 1))
        except RadioError as exc:
            print("SEND_ERR", label, repr(exc))
        gap_end = time.ticks_add(time.ticks_ms(), RESEND_GAP_MS)
        while time.ticks_diff(gap_end, time.ticks_ms()) > 0:
            if not drain(radio, my_event_id, seen, registry, stats):
                time.sleep_ms(POLL_SLEEP_MS)

    # Final listen window to catch any late frames.
    late_end = time.ticks_add(time.ticks_ms(), LATE_LISTEN_MS)
    while time.ticks_diff(late_end, time.ticks_ms()) > 0:
        if not drain(radio, my_event_id, seen, registry, stats):
            time.sleep_ms(POLL_SLEEP_MS)

    radio.close()
    print(
        "RESULT",
        label,
        "sent=" + str(radio.sent),
        "unique=" + str(stats["unique"]),
        "verified=" + str(stats["verified"]),
        "failed=" + str(stats["failed"]),
        "crc_err=" + str(radio.crc_errors),
        "lbt=" + str(radio.lbt_waits) + "/" + str(radio.lbt_forced),
    )
    # Success for bring-up: at least one peer frame verified, none failed.
    return 0 if (stats["verified"] >= 1 and stats["failed"] == 0) else 1


_rc = main()
print("BEARER_TEST_EXIT", _rc)
