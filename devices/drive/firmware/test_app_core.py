"""On-device validation of the Drive app core (wawet_app).

Runs the app core's ingest/auth/guard logic against a stub bearer on a
Heltec/ESP32-S3 via mpremote; needs no radio and no muReticulum. Mirrors the
host tests (tests/test_wawet_app_host.py) so the core guards are proven on the
MicroPython target: signed frames accepted, tampered/expired/future rejected,
duplicates counted, and D03 reports withheld without a fresh fix.
"""

from wawet_app import DriveApp, Fix
from wawet_proto import RoadEvent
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


class StubRadio:
    """Queue-backed bearer stand-in (no RF)."""

    def __init__(self):
        self.queued = []
        self.sent = []
        self.closed = False

    def poll(self):
        return self.queued.pop(0) if self.queued else None

    def send(self, payload):
        self.sent.append(bytes(payload))

    def close(self):
        self.closed = True


class FixLoc:
    """Location seam returning a canned fix."""

    def __init__(self, fix):
        self._fix = fix

    def fix(self):
        return self._fix


def main():
    # Public deterministic test fixtures, built locally. Not key material.
    id_b = bytes(range(16))
    mat_b = bytes(range(32))
    key = KeyPair(id_b, mat_b)
    reg = KeyRegistry()
    reg.pin(id_b, mat_b)
    now = [100000]

    def clock():
        return now[0]

    def frame(event_id, created, lat=5150000, ttl=900):
        ev = RoadEvent(event_id, 1, lat, 0, 9000, created, ttl, 5000)
        return encode_signed(sign_event(ev, key))

    radio = StubRadio()
    app = DriveApp(radio, reg, key, clock)

    good = frame(bytes([0xC1]) * 16, now[0])
    check("valid_frame_ingested", app.ingest(good) is not None)
    check("received_counted", app.metrics.get("received") == 1)

    bad = bytearray(good)
    bad[-1] ^= 0xFF
    check("tampered_rejected", app.ingest(bytes(bad)) is None)
    check("unauthenticated_counted", app.metrics.get("unauthenticated") == 1)

    check(
        "expired_dropped",
        app.ingest(frame(bytes([0xC2]) * 16, now[0] - 5000)) is None,
    )
    check(
        "future_dropped",
        app.ingest(frame(bytes([0xC3]) * 16, now[0] + 100)) is None,
    )

    app.ingest(good)  # second sight of the same event id
    check("duplicate_counted", app.metrics.get("duplicate") == 1)

    check("report_withheld_without_fix", app.report() is None)
    check("withholding_counted", app.metrics.get("report_withheld_no_fix") == 1)

    radio2 = StubRadio()
    app2 = DriveApp(radio2, reg, key, clock, location=FixLoc(Fix(5150000, 0, 9000, fresh=True)))
    check("report_with_fresh_fix_sent", app2.report(category=1) is not None)
    check("frame_on_wire", len(radio2.sent) == 1)
    check(
        "sent_frame_verifies",
        bool(radio2.sent) and signature_valid(decode_signed(radio2.sent[0]), reg),
    )

    failed = sum(1 for _, ok in _results if not ok)
    print("SUMMARY total=%d passed=%d failed=%d" % (len(_results), len(_results) - failed, failed))
    return failed


_rc = main()
print("DEVICE_TEST_EXIT", _rc)
