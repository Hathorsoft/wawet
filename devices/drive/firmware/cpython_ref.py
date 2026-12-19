"""CPython reference for the device bit-exact cross-check.

Encodes the same events with the same deterministic fixtures as the on-device
test and prints identical VECTORS lines, so the two outputs can be diffed
externally. Uses the repo's real wawet.protocol / wawet.security (CPython),
which the MicroPython port claims to match bit-for-bit.
"""

import os
import sys

# Resolve the repo's packages/ relative to this file (devices/drive/firmware/),
# so the cross-check runs from any checkout, not just one machine.
_REPO_PACKAGES = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), os.pardir, os.pardir, os.pardir, "packages"
)
sys.path.insert(0, _REPO_PACKAGES)

from wawet.protocol import RoadEvent, encode
from wawet.security import KeyPair, encode_signed, sign_event


def main():
    id_b = bytes(range(16))
    mat_b = bytes(range(32))
    events = [
        ("heading0", RoadEvent(b"e" * 16, 1, 5220000, 90000, 0, 1000, 900, 5000)),
        ("noheading", RoadEvent(b"e" * 16, 2, 5150000, -10000, None, 2000, 600, 3000)),
    ]
    kp = KeyPair(id_b, mat_b)
    for name, ev in events:
        v1 = encode(ev)
        v2 = encode_signed(sign_event(ev, kp))
        print("VECTORS %s v1=%s v2=%s" % (name, v1.hex(), v2.hex()))


main()
