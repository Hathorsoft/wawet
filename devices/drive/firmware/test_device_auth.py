"""On-device validation of the MicroPython protocol/auth port.

Prints the frames it encodes for a fixed set of events (VECTORS lines) so they
can be diffed against the CPython reference output, then runs self-contained
security checks (tamper / unpinned / rotation / retirement / malformed). Run on
a Heltec/ESP32-S3 via mpremote; needs no muReticulum and no radio.
"""

from wawet_proto import ProtocolError, RoadEvent, decode, encode
from wawet_sec import (
    KeyPair,
    KeyRegistry,
    decode_signed,
    encode_signed,
    sign_event,
    signature_valid,
)

_results = []


def check(name, cond):
    _results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name)


def main():
    # Public deterministic test fixtures, built locally. Not key material.
    id_b = bytes(range(16))
    mat_b = bytes(range(32))
    mat_b2 = bytes(range(32, 64))
    events = [
        ("heading0", RoadEvent(b"e" * 16, 1, 5220000, 90000, 0, 1000, 900, 5000)),
        ("noheading", RoadEvent(b"e" * 16, 2, 5150000, -10000, None, 2000, 600, 3000)),
    ]
    kp = KeyPair(id_b, mat_b)
    reg = KeyRegistry()
    reg.pin(id_b, mat_b)

    signed = {}
    for name, ev in events:
        v1 = encode(ev)
        v2 = encode_signed(sign_event(ev, kp))
        signed[name] = v2
        print("VECTORS %s v1=%s v2=%s" % (name, v1.hex(), v2.hex()))

    ev = events[0][1]
    v2 = signed["heading0"]
    check("v2_roundtrip_verify_true", signature_valid(decode_signed(v2), reg))

    bad = bytearray(v2)
    bad[60] ^= 0xFF
    check("tamper_signature_rejected", not signature_valid(decode_signed(bytes(bad)), reg))

    rogue = KeyPair.new()
    rogue_frame = encode_signed(sign_event(ev, rogue))
    check("unpinned_key_rejected", not signature_valid(decode_signed(rogue_frame), reg))

    reg.rotate(id_b, mat_b2)
    check("rotate_invalidates_old", not signature_valid(decode_signed(v2), reg))
    kp2 = KeyPair(id_b, mat_b2)
    rotated_frame = encode_signed(sign_event(ev, kp2))
    check("rotate_new_key_verifies", signature_valid(decode_signed(rotated_frame), reg))

    reg.retire(id_b)
    check("retire_revokes", not signature_valid(decode_signed(rotated_frame), reg))

    try:
        decode(b"short")
        short_ok = False
    except ProtocolError:
        short_ok = True
    check("short_frame_rejected", short_ok)

    failed = sum(1 for _, ok in _results if not ok)
    print("SUMMARY total=%d passed=%d failed=%d" % (len(_results), len(_results) - failed, failed))
    return failed


_rc = main()
print("DEVICE_TEST_EXIT", _rc)
