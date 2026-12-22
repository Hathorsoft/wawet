"""Host-side tests for the location hybrid (``wawet_location.py``) under CPython.

The location hybrid is pure Python (providers + selector behind the agnostic
``LocationProvider`` seam), so it needs no board stubs - a controllable clock, a
real ``NmeaParser`` fed simulated NMEA, and the app core for integration. These
tests exercise the best-of-both selection (ADR 0012), the D03 ageing/withholding
on both sources, and the end-to-end wiring into ``DriveApp.report``.
"""

import os
import sys
import unittest

_FIRMWARE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "devices",
    "drive",
    "firmware",
)


def _load():
    """Import the firmware location + app modules (pure Python; no board stubs)."""
    added = _FIRMWARE not in sys.path
    if added:
        sys.path.insert(0, _FIRMWARE)
    try:
        import wawet_app
        import wawet_gps
        import wawet_location
        import wawet_proto
        import wawet_sec
    finally:
        if added:
            sys.path.remove(_FIRMWARE)
    return wawet_app, wawet_gps, wawet_location, wawet_proto, wawet_sec


def _sentence(body):
    """Build one valid NMEA-0183 sentence: correct XOR checksum + CRLF."""
    checksum = 0
    for ch in body.encode("ascii"):
        checksum ^= ch
    return f"${body}*{checksum:02X}\r\n".encode("ascii")


# A valid fixed-position sentence set: 48d07.038'N 011d31.000'E, 12:35:19 UTC,
# 23 Mar 1994, GPS fix quality 1, 8 satellites, course 084.4 deg.
_FIX_SENTENCES = (
    _sentence("GNZDA,123519,23,03,1994,00,00")
    + _sentence("GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W")
    + _sentence("GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,")
)
# A receiver-declared no-fix stream: RMC void, GGA quality 0 -> never fresh.
_NOFIX_SENTENCES = (
    _sentence("GNZDA,123519,23,03,1994,00,00")
    + _sentence("GPRMC,123519,V,,,,,,,,")
    + _sentence("GPGGA,123519,,,,,0,00,,,,,,,,,")
)


class Clock:
    """Controllable Unix-time callable (seconds), as in the app-core tests."""

    def __init__(self, start=100000):
        self.now = start

    def __call__(self):
        return self.now


class StubFix:
    """Minimal fix duck type for provider ageing tests (no parser needed)."""

    def __init__(self, fresh, epoch):
        self.fresh = fresh
        self.epoch_seconds = epoch
        self.latitude_e5 = 4811730
        self.longitude_e5 = 1151667
        self.heading_cdeg = 8440


class StubParser:
    """Parser stand-in exposing only ``.fix``."""

    def __init__(self, fix):
        self.fix = fix


class ConstProvider:
    """Location seam stub returning a constant fix (or None)."""

    def __init__(self, fix):
        self._fix = fix

    def fix(self):
        return self._fix


class GnssLocationProviderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app_mod, cls.gps_mod, cls.loc_mod, cls.proto, cls.sec = _load()

    def test_fresh_recent_fix_is_returned(self):
        parser = StubParser(StubFix(fresh=True, epoch=990))
        provider = self.loc_mod.GnssLocationProvider(parser, Clock(start=1000), 30)
        fix = provider.fix()
        self.assertIsNotNone(fix)
        self.assertTrue(fix.fresh)

    def test_stale_fix_is_withheld(self):
        parser = StubParser(StubFix(fresh=True, epoch=900))  # age 100 > 30
        provider = self.loc_mod.GnssLocationProvider(parser, Clock(start=1000), 30)
        self.assertIsNone(provider.fix())

    def test_not_fresh_is_none(self):
        parser = StubParser(StubFix(fresh=False, epoch=990))
        provider = self.loc_mod.GnssLocationProvider(parser, Clock(start=1000), 30)
        self.assertIsNone(provider.fix())

    def test_missing_epoch_cannot_be_aged_but_is_returned(self):
        # RMC 'A' without a parseable date: fresh True, epoch None -> returned.
        class NoEpochFix:
            fresh = True
            epoch_seconds = None
            latitude_e5 = 1
            longitude_e5 = 2
            heading_cdeg = None

        parser = StubParser(NoEpochFix())
        provider = self.loc_mod.GnssLocationProvider(parser, Clock(start=1000), 30)
        self.assertIsNotNone(provider.fix())

    def test_negative_max_age_is_rejected(self):
        with self.assertRaises(ValueError):
            self.loc_mod.GnssLocationProvider(
                StubParser(StubFix(True, 0)), Clock(), max_age_seconds=-1
            )

    def test_real_parser_end_to_end_and_ageing(self):
        clock = Clock(start=0)
        parser = self.gps_mod.NmeaParser()
        parser.feed(_FIX_SENTENCES)
        epoch = parser.fix.epoch_seconds
        self.assertIsNotNone(epoch)
        provider = self.loc_mod.GnssLocationProvider(parser, clock, 30)
        clock.now = epoch + 5  # recent
        fix = provider.fix()
        self.assertIsNotNone(fix)
        self.assertEqual(fix.latitude_e5, 4811730)
        self.assertEqual(fix.longitude_e5, 1151667)
        clock.now = epoch + 100  # stream stopped: age grows past the bound
        self.assertIsNone(provider.fix())

    def test_real_parser_nofix_stream_is_none(self):
        parser = self.gps_mod.NmeaParser()
        parser.feed(_NOFIX_SENTENCES)
        provider = self.loc_mod.GnssLocationProvider(parser, Clock(start=0), 30)
        self.assertIsNone(provider.fix())


class PhoneLocationProviderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app_mod, cls.gps_mod, cls.loc_mod, cls.proto, cls.sec = _load()

    def test_no_update_is_none(self):
        provider = self.loc_mod.PhoneLocationProvider(Clock(), 30)
        self.assertIsNone(provider.fix())

    def test_update_returns_fresh_fix(self):
        provider = self.loc_mod.PhoneLocationProvider(Clock(start=1000), 30)
        provider.update(4811730, 1151667, 8440)
        fix = provider.fix()
        self.assertIsNotNone(fix)
        self.assertTrue(fix.fresh)
        self.assertEqual(fix.latitude_e5, 4811730)
        self.assertEqual(fix.longitude_e5, 1151667)
        self.assertEqual(fix.heading_cdeg, 8440)

    def test_stale_phone_fix_is_withheld(self):
        clock = Clock(start=1000)
        provider = self.loc_mod.PhoneLocationProvider(clock, 30)
        provider.update(4811730, 1151667)
        clock.now = 1040  # age 40 > 30: the phone stopped supplying
        self.assertIsNone(provider.fix())

    def test_update_replaces_previous(self):
        provider = self.loc_mod.PhoneLocationProvider(Clock(start=1000), 30)
        provider.update(1, 2)
        provider.update(3, 4)
        fix = provider.fix()
        self.assertEqual(fix.latitude_e5, 3)
        self.assertEqual(fix.longitude_e5, 4)

    def test_negative_max_age_is_rejected(self):
        with self.assertRaises(ValueError):
            self.loc_mod.PhoneLocationProvider(Clock(), max_age_seconds=-1)


class LocationSelectorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app_mod, cls.gps_mod, cls.loc_mod, cls.proto, cls.sec = _load()

    def _fix(self, lat):
        return self.app_mod.Fix(lat, 222, 8440, fresh=True)

    def test_gnss_preferred_over_phone_when_both_fresh(self):
        gnss = ConstProvider(self._fix(111))
        phone = ConstProvider(self._fix(333))
        selector = self.loc_mod.LocationSelector([gnss, phone])
        self.assertEqual(selector.fix().latitude_e5, 111)

    def test_phone_used_when_gnss_absent(self):
        phone = ConstProvider(self._fix(333))
        selector = self.loc_mod.LocationSelector([ConstProvider(None), phone])
        self.assertEqual(selector.fix().latitude_e5, 333)

    def test_none_when_no_provider_has_a_fresh_fix(self):
        selector = self.loc_mod.LocationSelector([ConstProvider(None), ConstProvider(None)])
        self.assertIsNone(selector.fix())

    def test_stale_gnss_falls_back_to_phone(self):
        clock = Clock(start=1000)
        gnss = self.loc_mod.GnssLocationProvider(
            StubParser(StubFix(fresh=True, epoch=900)), clock, 30
        )  # stale -> None
        phone = ConstProvider(self._fix(333))
        selector = self.loc_mod.LocationSelector([gnss, phone])
        self.assertEqual(selector.fix().latitude_e5, 333)

    def test_preference_order_is_respected(self):
        first = ConstProvider(self._fix(111))
        second = ConstProvider(self._fix(333))
        selector = self.loc_mod.LocationSelector([second, first])
        self.assertEqual(selector.fix().latitude_e5, 333)


class LocationSelectorAppIntegrationTest(unittest.TestCase):
    """The hybrid must work as the app's ``location`` seam with no app edits."""

    @classmethod
    def setUpClass(cls):
        cls.app_mod, cls.gps_mod, cls.loc_mod, cls.proto, cls.sec = _load()

    class _Radio:
        def __init__(self):
            self.sent = []
            self.closed = False

        def poll(self):
            return None

        def send(self, payload):
            self.sent.append(bytes(payload))

        def close(self):
            self.closed = True

    def setUp(self):
        self.clock = Clock()
        key_id = bytes([0xA1]) * 16
        secret = bytes([0xB2]) * 32
        self.key = self.sec.KeyPair(key_id, secret)
        self.registry = self.sec.KeyRegistry()
        self.registry.pin(self.key.key_id, self.key.secret)

    def _app(self, location):
        return self.app_mod.DriveApp(
            radio=self._Radio(),
            registry=self.registry,
            key=self.key,
            clock=self.clock,
            location=location,
        )

    def test_report_uses_gnss_when_available(self):
        gnss = ConstProvider(self.app_mod.Fix(5150000, 0, 9000, fresh=True))
        phone = ConstProvider(self.app_mod.Fix(4811730, 1151667, 8440, fresh=True))
        app = self._app(self.loc_mod.LocationSelector([gnss, phone]))
        event = app.report()
        self.assertIsNotNone(event)
        self.assertEqual(event.latitude_e5, 5150000)  # GNSS (preferred) won
        self.assertEqual(app.metrics.get("sent"), 1)

    def test_report_uses_phone_when_gnss_absent(self):
        phone = ConstProvider(self.app_mod.Fix(4811730, 1151667, 8440, fresh=True))
        app = self._app(self.loc_mod.LocationSelector([ConstProvider(None), phone]))
        event = app.report()
        self.assertIsNotNone(event)
        self.assertEqual(event.latitude_e5, 4811730)  # phone covered the indoors case
        self.assertEqual(app.metrics.get("sent"), 1)

    def test_report_withheld_when_neither_source_is_fresh(self):
        app = self._app(self.loc_mod.LocationSelector([ConstProvider(None), ConstProvider(None)]))
        self.assertIsNone(app.report())
        self.assertEqual(app.metrics.get("report_withheld_no_fix"), 1)
        self.assertEqual(len(app.radio.sent), 0)


if __name__ == "__main__":
    unittest.main()
