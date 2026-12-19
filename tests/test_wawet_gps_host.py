"""Host-side tests for the GPS/NMEA receive core (``wawet_gps.py``) under CPython.

The parser is pure Python (no board imports), so it needs no machine/lora stubs
- just synthetic NMEA sentences with computed checksums. These tests back the
card 06 bench spike: checksum verification, GGA/RMC/ZDA parsing, coordinate
conversion to the repo's e5 convention, the D03 freshness gate, epoch maths
cross-checked against ``datetime``, and garbage robustness (never raises).
"""

import os
import sys
import unittest
from datetime import UTC, datetime

_FIRMWARE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "devices",
    "drive",
    "firmware",
)


def _load():
    """Import the firmware GPS module (pure Python; no board stubs needed)."""
    added = _FIRMWARE not in sys.path
    if added:
        sys.path.insert(0, _FIRMWARE)
    try:
        import wawet_gps
    finally:
        if added:
            sys.path.remove(_FIRMWARE)
    return wawet_gps


def sentence(body):
    """Build a valid NMEA sentence (checksum computed) from a body."""
    checksum = 0
    for ch in body.encode("ascii"):
        checksum ^= ch
    return f"${body}*{checksum:02X}\r\n"


def corrupt(text):
    """Return the same sentence with a flipped (wrong) checksum."""
    head, _star, cs = text.strip().partition("*")
    return f"${head}*{int(cs, 16) ^ 0xFF:02X}\r\n"


RMC_FIX = "GPRMC,123519,A,5130.0000,N,00000.0000,E,0.10,89.91,191226,002.3,W,"
RMC_VOID = "GPRMC,123519,V,,,,,0.00,0.00,191226,,N,"
GGA_CLASSIC = "GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,"


class ParserBasicsTests(unittest.TestCase):
    def setUp(self):
        self.gps = _load()
        self.parser = self.gps.NmeaParser()

    def test_initial_state_has_no_fix(self):
        self.assertFalse(self.parser.fix.fresh)
        self.assertIsNone(self.parser.fix.latitude_e5)
        self.assertEqual(sum(self.parser.stats.values()), 0)

    def test_empty_feed_is_harmless(self):
        self.parser.feed(b"")
        self.assertFalse(self.parser.fix.fresh)

    def test_gga_parses_fields_without_rmc(self):
        self.parser.feed(sentence(GGA_CLASSIC).encode())
        fix = self.parser.fix
        self.assertEqual(fix.quality, 1)
        self.assertEqual(fix.satellites, 8)
        self.assertAlmostEqual(fix.hdop, 0.9)
        self.assertEqual(fix.utc_time, "123519")
        # Coordinates present but no RMC status: not fresh (D03 fail-closed).
        self.assertFalse(fix.fresh)
        self.assertEqual(fix.latitude_e5, 4811730)
        self.assertEqual(fix.longitude_e5, 1151667)

    def test_rmc_active_fix_is_fresh(self):
        self.parser.feed(sentence(RMC_FIX).encode())
        fix = self.parser.fix
        self.assertTrue(fix.fresh)
        self.assertEqual(fix.latitude_e5, 5150000)
        self.assertEqual(fix.longitude_e5, 0)
        self.assertEqual(fix.heading_cdeg, 8991)
        self.assertEqual(fix.utc_date, "261219")
        self.assertEqual(fix.utc_time, "123519")

    def test_rmc_void_clears_position(self):
        self.parser.feed(sentence(RMC_FIX).encode())
        self.assertTrue(self.parser.fix.fresh)
        self.parser.feed(sentence(RMC_VOID).encode())
        self.assertFalse(self.parser.fix.fresh)
        self.assertIsNone(self.parser.fix.latitude_e5)

    def test_gga_then_rmc_merges_into_fresh(self):
        self.parser.feed(sentence(GGA_CLASSIC).encode())
        self.assertFalse(self.parser.fix.fresh)
        self.parser.feed(sentence(RMC_FIX).encode())
        self.assertTrue(self.parser.fix.fresh)

    def test_southern_western_hemisphere_signs(self):
        body = "GPRMC,120000,A,3351.7500,S,01824.6000,W,0.0,0.0,191226,,N,"
        self.parser.feed(sentence(body).encode())
        self.assertEqual(self.parser.fix.latitude_e5, -3386250)
        self.assertEqual(self.parser.fix.longitude_e5, -1841000)

    def test_talker_variants_all_parse(self):
        for talker in ("GN", "GP", "BD", "GL", "QZ"):
            parser = self.gps.NmeaParser()
            parser.feed(sentence(talker + RMC_FIX[2:]).encode())
            self.assertTrue(parser.fix.fresh, talker)
            self.assertEqual(parser.stats["rmc"], 1)

    def test_talker_less_sentence_parses(self):
        body = "GGA,123519,5130.0000,N,00000.0000,E,1,04,1.0,10.0,M,45.0,M,,"
        self.parser.feed(sentence(body).encode())
        self.assertEqual(self.parser.stats["gga"], 1)
        self.assertEqual(self.parser.fix.latitude_e5, 5150000)

    def test_zda_sets_date(self):
        self.parser.feed(sentence("GNZDA,123519,19,12,2026,0,0").encode())
        self.assertEqual(self.parser.stats["zda"], 1)
        self.assertEqual(self.parser.fix.utc_date, "261219")
        # ZDA carries time AND date, so the epoch is computable immediately.
        expected = int(datetime(2026, 12, 19, 12, 35, 19, tzinfo=UTC).timestamp())
        self.assertEqual(self.parser.fix.epoch_seconds, expected)
        self.parser.feed(sentence(RMC_FIX).encode())
        self.assertTrue(self.parser.fix.fresh)

    def test_unknown_sentence_types_counted_and_skipped(self):
        self.parser.feed(sentence("GPVTG,054.7,T,034.7,M,0.0,N,K,0.0,K").encode())
        self.assertEqual(self.parser.stats["other"], 1)
        self.assertEqual(self.parser.stats["seen"], 1)
        self.assertFalse(self.parser.fix.fresh)

    def test_recent_raw_window_capped(self):
        for _ in range(20):
            self.parser.feed(sentence(RMC_VOID).encode())
        self.assertLessEqual(len(self.parser.recent), 8)


class ChecksumTests(unittest.TestCase):
    def setUp(self):
        self.gps = _load()
        self.parser = self.gps.NmeaParser()

    def test_wrong_checksum_rejected(self):
        self.parser.feed(corrupt(sentence(RMC_FIX)).encode())
        self.assertEqual(self.parser.stats["checksum_error"], 1)
        self.assertFalse(self.parser.fix.fresh)

    def test_lowercase_checksum_accepted(self):
        text = sentence(RMC_FIX)
        head, _star, cs = text.strip().partition("*")
        self.parser.feed(f"${head}*{cs.lower()}\r\n".encode())
        self.assertTrue(self.parser.fix.fresh)

    def test_missing_checksum_rejected(self):
        self.parser.feed(b"$GPGGA,123519\r\n")
        self.assertEqual(self.parser.stats["malformed"], 1)

    def test_non_nmea_line_rejected(self):
        self.parser.feed(b"some noise without a dollar\r\n")
        self.assertEqual(self.parser.stats["seen"], 1)
        self.assertEqual(self.parser.stats["malformed"], 1)


class RobustnessTests(unittest.TestCase):
    def setUp(self):
        self.gps = _load()

    def test_split_sentences_reassemble(self):
        parser = self.gps.NmeaParser()
        text = sentence(RMC_FIX).encode()
        parser.feed(text[:10])
        parser.feed(text[10:])
        self.assertTrue(parser.fix.fresh)

    def test_dollar_restart_discards_partial(self):
        parser = self.gps.NmeaParser()
        parser.feed(b"$GPGGA,123519,513")  # incomplete, never terminated
        parser.feed(sentence(RMC_FIX).encode())
        self.assertTrue(parser.fix.fresh)
        self.assertEqual(parser.stats["seen"], 1)

    def test_line_overflow_bounded_and_counted(self):
        parser = self.gps.NmeaParser(max_line=80)
        parser.feed(b"$GPGGA," + b"A" * 100)  # 106-byte line exceeds the cap
        parser.feed(b"\r\n")
        self.assertGreater(parser.stats["line_overflow"], 0)
        # Still alive: a valid sentence parses after the overflow.
        parser.feed(sentence(RMC_FIX).encode())
        self.assertTrue(parser.fix.fresh)

    def test_max_line_validation(self):
        with self.assertRaises(ValueError):
            self.gps.NmeaParser(max_line=4)

    def test_binary_garbage_never_raises(self):
        parser = self.gps.NmeaParser()
        parser.feed(bytes(range(256)))
        parser.feed(b"\x00\x01\xff$*\r\n!\x80\x81\n")
        self.assertFalse(parser.fix.fresh)
        for value in parser.stats.values():
            self.assertIsInstance(value, int)

    def test_bad_time_fields_never_set_fresh(self):
        parser = self.gps.NmeaParser()
        parser.feed(sentence("GNRMC,235960,A,5130.0000,N,00000.0000,E,0,0,191226,,N,").encode())
        self.assertFalse(parser.fix.fresh)
        self.assertIsNone(parser.fix.utc_time)
        self.assertGreater(parser.stats["parse_error"], 0)
        parser.feed(sentence("GNRMC,1235AB,A,5130.0000,N,00000.0000,E,0,0,191226,,N,").encode())
        self.assertIsNone(parser.fix.utc_time)

    def test_out_of_range_coordinates_rejected(self):
        parser = self.gps.NmeaParser()
        parser.feed(sentence("GPRMC,120000,A,9100.0000,N,00000.0000,E,0,0,191226,,N,").encode())
        self.assertIsNone(parser.fix.latitude_e5)  # 91 degrees latitude is invalid
        self.assertFalse(parser.fix.fresh)

    def test_missing_hemisphere_rejected(self):
        parser = self.gps.NmeaParser()
        parser.feed(sentence("GPRMC,120000,A,5130.0000,,00000.0000,E,0,0,191226,,N,").encode())
        self.assertIsNone(parser.fix.latitude_e5)

    def test_str_and_bytearray_feeds(self):
        parser = self.gps.NmeaParser()
        parser.feed(sentence(RMC_FIX))  # str
        self.assertTrue(parser.fix.fresh)
        parser2 = self.gps.NmeaParser()
        parser2.feed(bytearray(sentence(RMC_FIX).encode()))
        self.assertTrue(parser2.fix.fresh)


class EpochTests(unittest.TestCase):
    def setUp(self):
        self.gps = _load()

    def test_epoch_matches_datetime_oracle(self):
        cases = [
            (2026, 12, 19, 12, 35, 19),
            (2000, 1, 1, 0, 0, 0),
            (2036, 2, 29, 23, 59, 59),
            (2024, 2, 29, 6, 30, 0),
            (2027, 6, 15, 1, 2, 3),
        ]
        for year, month, day, hour, minute, second in cases:
            body = (
                f"GNRMC,{hour:02d}{minute:02d}{second:02d},A,5130.0000,N,00000.0000,E,0,0,"
                f"{day:02d}{month:02d}{year % 100:02d},,N,"
            )
            parser = self.gps.NmeaParser()
            parser.feed(sentence(body).encode())
            expected = int(datetime(year, month, day, hour, minute, second, tzinfo=UTC).timestamp())
            self.assertEqual(parser.fix.epoch_seconds, expected, (year, month, day))

    def test_days_from_civil_matches_known_values(self):
        # 1970-01-01 is the epoch; 2000-01-01 is 10957 days after it.
        self.assertEqual(self.gps._days_from_civil(1970, 1, 1), 0)
        self.assertEqual(self.gps._days_from_civil(2000, 1, 1), 10957)


class SeamCompatibilityTests(unittest.TestCase):
    def test_gps_fix_duck_types_app_fix(self):
        gps = _load()
        fix = gps.GpsFix()
        for attribute in ("latitude_e5", "longitude_e5", "heading_cdeg", "fresh"):
            self.assertTrue(hasattr(fix, attribute), attribute)

    def test_describe_reports_both_states(self):
        gps = _load()
        parser = gps.NmeaParser()
        self.assertIn("no fresh fix", parser.fix.describe())
        parser.feed(sentence(RMC_FIX).encode())
        self.assertIn("FIX", parser.fix.describe())


if __name__ == "__main__":
    unittest.main()
