"""Host-side tests for the GPS/NMEA receive core (``wawet_gps.py``) under CPython.

The parser is pure Python (no board imports), so it needs no machine/lora stubs
- just synthetic NMEA sentences with computed checksums. These tests back the
card 06 bench spike: checksum verification, GGA/RMC/ZDA/GSA/GSV/VTG parsing,
coordinate conversion to the repo's e5 convention, the D03 freshness gate,
GSA/GSV/VTG diagnostic fields (fix type, satellites used/in view, C/N0, DOP,
speed/course), the ANTENNA OPEN inertness regression (a passive-antenna status
message must never invalidate a valid fix), epoch maths cross-checked against
``datetime``, and garbage robustness (never raises).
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
        # GST (pseudometer ranging error) is a real NMEA type the parser does
        # not handle; it must be counted as "other" and skipped, never parsed.
        self.parser.feed(sentence("GPGST,123519,1.1,2.2,3.3,4.4,5.5,6.6,7.7,8.8").encode())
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


class ReviewRegressionTests(unittest.TestCase):
    """Regression tests for adversarial review round 1 (fail-closed verdict).

    Each test pins a defect the reviewer found and the fix closed, so a
    regression cannot slip back in silently.
    """

    def setUp(self):
        self.gps = _load()

    def test_inf_nan_coordinates_rejected_not_crash(self):
        # Checksum-valid sentences carrying "-inf"/"nan" coordinate fields must
        # be rejected (None) and must not raise OverflowError/ValueError from
        # int(inf) (review logic error 2).
        for bad in ("-inf", "nan", "inf"):
            parser = self.gps.NmeaParser()
            body = f"GPRMC,120000,A,{bad},N,00000.0000,E,0,0,191226,,N,"
            parser.feed(sentence(body).encode())
            self.assertIsNone(parser.fix.latitude_e5, bad)
            self.assertFalse(parser.fix.fresh, bad)

    def test_latitude_range_hole_closed(self):
        # 90 deg 30 min passed the old `degrees > 90` check (90 is not > 90)
        # and yielded 9050000; the decimal bound now rejects it (logic error 3).
        parser = self.gps.NmeaParser()
        parser.feed(sentence("GPRMC,120000,A,9030.0000,N,00000.0000,E,0,0,191226,,N,").encode())
        self.assertIsNone(parser.fix.latitude_e5)
        self.assertFalse(parser.fix.fresh)

    def test_longitude_range_hole_closed(self):
        parser = self.gps.NmeaParser()
        parser.feed(sentence("GPRMC,120000,A,5130.0000,N,18030.0000,E,0,0,191226,,N,").encode())
        self.assertIsNone(parser.fix.longitude_e5)
        self.assertFalse(parser.fix.fresh)

    def test_exactly_sixty_minutes_rejected(self):
        parser = self.gps.NmeaParser()
        parser.feed(sentence("GPRMC,120000,A,8960.0000,N,00000.0000,E,0,0,191226,,N,").encode())
        self.assertIsNone(parser.fix.latitude_e5)

    def test_coordinate_without_decimal_point_rejected(self):
        # NMEA coordinates always carry a decimal point; a bare "5130" is
        # malformed and must not be read as 51 deg 30 min.
        parser = self.gps.NmeaParser()
        parser.feed(sentence("GPRMC,120000,A,5130,N,00000.0000,E,0,0,191226,,N,").encode())
        self.assertIsNone(parser.fix.latitude_e5)

    def test_gga_no_fix_contradiction_blocks_fresh(self):
        # A GGA declaring no-fix (quality 0) contradicts RMC 'A'; the gate must
        # not report fresh over a receiver-declared no-fix (design concern 1c).
        parser = self.gps.NmeaParser()
        parser.feed(
            sentence("GPGGA,123519,5130.0000,N,00000.0000,E,0,00,0.9,545.4,M,46.9,M,,").encode()
        )
        parser.feed(sentence(RMC_FIX).encode())
        self.assertFalse(parser.fix.fresh)

    def test_malformed_time_clears_stale_time(self):
        # A valid fix followed by a corrupted time field must not keep the old
        # time as fresh (D03 fail-closed).
        parser = self.gps.NmeaParser()
        parser.feed(sentence(RMC_FIX).encode())
        self.assertTrue(parser.fix.fresh)
        parser.feed(sentence("GPRMC,12AB59,A,5130.0000,N,00000.0000,E,0,0,191226,,N,").encode())
        self.assertFalse(parser.fix.fresh)
        self.assertIsNone(parser.fix.utc_time)

    def test_malformed_date_clears_stale_date(self):
        parser = self.gps.NmeaParser()
        parser.feed(sentence(RMC_FIX).encode())
        self.assertIsNotNone(parser.fix.utc_date)
        parser.feed(sentence("GPRMC,123519,A,5130.0000,N,00000.0000,E,0,0,310226,,N,").encode())
        self.assertIsNone(parser.fix.utc_date)
        self.assertIsNone(parser.fix.epoch_seconds)

    def test_rmc_active_with_empty_coords_not_fresh(self):
        parser = self.gps.NmeaParser()
        parser.feed(sentence("GPRMC,123519,A,,,,,0.00,0.00,191226,,N,").encode())
        self.assertFalse(parser.fix.fresh)
        self.assertIsNone(parser.fix.latitude_e5)

    def test_valid_ymd_leap_aware(self):
        self.assertTrue(self.gps._valid_ymd(2024, 2, 29))  # leap year
        self.assertFalse(self.gps._valid_ymd(2026, 2, 29))  # non-leap
        self.assertTrue(self.gps._valid_ymd(2000, 2, 29))  # div-400 leap
        self.assertFalse(self.gps._valid_ymd(2026, 2, 30))
        self.assertFalse(self.gps._valid_ymd(2026, 4, 31))
        self.assertFalse(self.gps._valid_ymd(2026, 13, 1))


class DiagnosticSentenceTests(unittest.TestCase):
    """GSA/GSV/VTG diagnostics + the ANTENNA OPEN inertness regression.

    Maintainer (21 Dec 2026): the L76K carrier has an integrated passive
    ceramic patch antenna, and Quectel confirms "ANTENNA OPEN" is expected
    with a passive antenna (antenna detection measures VDD_RF current, which
    is zero for a passive antenna). It must never invalidate a valid fix, and
    the GSA/GSV/VTG diagnostics must never gate ``fresh``.
    """

    def setUp(self):
        self.gps = _load()
        self.parser = self.gps.NmeaParser()

    def test_gsa_parses_fix_type_sats_and_dop(self):
        # 3D fix, 8 satellites used, PDOP/VDOP present (12 PRN slots, 4 empty).
        prns = ["01", "02", "03", "04", "05", "06", "07", "08"] + [""] * 4
        body = "GNGSA," + ",".join(["A", "3"] + prns + ["1.5", "0.9", "1.2"])
        self.parser.feed(sentence(body).encode())
        fix = self.parser.fix
        self.assertEqual(self.parser.stats["gsa"], 1)
        self.assertEqual(fix.fix_type, 3)
        self.assertEqual(fix.sv_used, 8)
        self.assertAlmostEqual(fix.pdop, 1.5)
        self.assertAlmostEqual(fix.vdop, 1.2)

    def test_gsa_no_fix_type_is_one(self):
        prns = [""] * 12
        body = "GNGSA," + ",".join(["A", "1"] + prns + ["99.99", "99.99", "99.99"])
        self.parser.feed(sentence(body).encode())
        self.assertEqual(self.parser.fix.fix_type, 1)
        self.assertEqual(self.parser.fix.sv_used, 0)

    def test_gsv_parses_in_view_and_cn0(self):
        # Two-part GPS GSV: 8 in view, C/N0 on three of them (one blank).
        s1 = "GPGSV," + ",".join(
            [
                "2",
                "1",
                "08",
                "01",
                "45",
                "120",
                "35",
                "02",
                "50",
                "090",
                "40",
                "03",
                "30",
                "200",
                "",
            ]
        )
        s2 = "GPGSV," + ",".join(["2", "2", "08", "04", "60", "300", "25"])
        self.parser.feed(sentence(s1).encode())
        self.parser.feed(sentence(s2).encode())
        fix = self.parser.fix
        self.assertEqual(self.parser.stats["gsv"], 2)
        self.assertEqual(fix.sv_in_view, 8)  # field 3 of the GPS constellation
        self.assertEqual(fix.cn0_max, 40)
        self.assertAlmostEqual(fix.cn0_avg, 100 / 3, places=2)  # (35+40+25)/3

    def test_gsv_multi_constellation_sums_in_view(self):
        gps = "GPGSV," + ",".join(["1", "1", "04", "01", "45", "120", "30"])
        glonass = "GLGSV," + ",".join(["1", "1", "03", "70", "35", "086", "28"])
        self.parser.feed(sentence(gps).encode())
        self.parser.feed(sentence(glonass).encode())
        self.assertEqual(self.parser.fix.sv_in_view, 7)  # GPS 4 + GLONASS 3
        self.assertEqual(self.parser.fix.cn0_max, 30)

    def test_vtg_parses_speed_and_course(self):
        body = "GNVTG," + ",".join(["054.7", "T", "034.7", "M", "0.10", "N", "0.2", "K"])
        self.parser.feed(sentence(body).encode())
        fix = self.parser.fix
        self.assertEqual(self.parser.stats["vtg"], 1)
        self.assertAlmostEqual(fix.course_true, 54.7)
        self.assertAlmostEqual(fix.speed_knots, 0.10)

    def test_antenna_open_does_not_invalidate_a_valid_fix(self):
        # Regression (maintainer, 21 Dec 2026): ANTENNA OPEN is expected with
        # the L76K's integrated passive antenna and must NOT clear a valid fix.
        self.parser.feed(sentence(GGA_CLASSIC).encode())
        self.parser.feed(sentence(RMC_FIX).encode())
        self.assertTrue(self.parser.fix.fresh)
        lat_before = self.parser.fix.latitude_e5
        for _ in range(5):
            self.parser.feed(sentence("GPTXT,01,01,01,ANTENNA OPEN").encode())
        fix = self.parser.fix
        self.assertTrue(fix.fresh)  # still fresh
        self.assertEqual(fix.latitude_e5, lat_before)  # position unchanged
        self.assertEqual(self.parser.stats["other"], 5)  # TXT counted, inert
        self.assertEqual(self.parser.stats["gga"], 1)
        self.assertEqual(self.parser.stats["rmc"], 1)

    def test_antenna_open_alone_never_creates_a_fix(self):
        self.parser.feed(sentence("GPTXT,01,01,01,ANTENNA OPEN").encode())
        self.assertFalse(self.parser.fix.fresh)
        self.assertIsNone(self.parser.fix.latitude_e5)

    def test_diagnostics_do_not_gate_fresh(self):
        # A full diagnostic set (GSA/GSV/VTG) plus a valid RMC stays fresh;
        # the diagnostics themselves never block or create the gate.
        prns = ["01", "02", "03"] + [""] * 9
        gsa = "GNGSA," + ",".join(["A", "3"] + prns + ["1.5", "0.9", "1.2"])
        gsv = "GPGSV," + ",".join(["1", "1", "03", "01", "45", "120", "35"])
        vtg = "GNVTG," + ",".join(["054.7", "T", "034.7", "M", "0.10", "N", "0.2", "K"])
        self.parser.feed(sentence(gsa).encode())
        self.parser.feed(sentence(gsv).encode())
        self.parser.feed(sentence(vtg).encode())
        self.assertFalse(self.parser.fix.fresh)  # no RMC 'A' yet
        self.parser.feed(sentence(RMC_FIX).encode())
        self.assertTrue(self.parser.fix.fresh)
        self.assertEqual(self.parser.fix.fix_type, 3)
        self.assertEqual(self.parser.fix.sv_in_view, 3)


if __name__ == "__main__":
    unittest.main()
