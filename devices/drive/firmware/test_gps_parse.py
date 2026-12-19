"""On-device GPS parse validation (wawet_gps) - receive-only, no RF, no flash.

Feeds fixture NMEA sentences through the parser on the board to prove the full
parse path works under MicroPython (decode, field splitting, coordinate
conversion, epoch arithmetic, D03 gate, checksum rejection). The bench dry run
(test_gps_spike.py) only proved the UART/harness loop: with seen=0 and no
module fitted, _sentence() never ran on hardware, so this harness closes that
gap. Run it again with the L76K fitted for live evidence.

Usage:
    mpremote connect /dev/ttyACM<n> fs cp wawet_gps.py test_gps_parse.py :
    mpremote connect /dev/ttyACM<n> exec "import test_gps_parse"
"""

from wawet_gps import NmeaParser

_results = []


def check(name, cond):
    _results.append((name, bool(cond)))
    print("PASS" if cond else "FAIL", name)


def sentence(body):
    cs = 0
    for ch in body.encode("ascii"):
        cs ^= ch
    return "$%s*%02X\r\n" % (body, cs)


def corrupt(text):
    head, _star, cs = text.strip().partition("*")
    return "$%s*%02X\r\n" % (head, int(cs, 16) ^ 0xFF)


GGA = "GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,"
RMC = "GPRMC,123519,A,5130.0000,N,00000.0000,E,0.10,89.91,191226,002.3,W,"
RMC_VOID = "GPRMC,123519,V,,,,,0.00,0.00,191226,,N,"
# Host-verified constant: 2026-12-19 12:35:19 UTC (datetime oracle, host tests).
EPOCH_2026_12_19 = 1797683719


def main():
    p = NmeaParser()
    check("initial_not_fresh", not p.fix.fresh)
    check("initial_lat_none", p.fix.latitude_e5 is None)

    p.feed(sentence(GGA).encode())
    check("gga_quality", p.fix.quality == 1)
    check("gga_sats", p.fix.satellites == 8)
    check("gga_not_fresh_alone", not p.fix.fresh)
    check("gga_lat_parsed", p.fix.latitude_e5 == 4811730)

    p.feed(sentence(RMC).encode())
    f = p.fix
    check("rmc_fresh", f.fresh)
    check("rmc_lat", f.latitude_e5 == 5150000)
    check("rmc_lon", f.longitude_e5 == 0)
    check("rmc_heading", f.heading_cdeg == 8991)
    check("rmc_time", f.utc_time == "123519")
    check("rmc_date", f.utc_date == "261219")
    check("epoch_matches_host", f.epoch_seconds == EPOCH_2026_12_19)
    check("describe_says_fix", "FIX" in f.describe())

    p.feed(sentence(RMC_VOID).encode())
    check("void_not_fresh", not p.fix.fresh)
    check("void_lat_none", p.fix.latitude_e5 is None)

    p2 = NmeaParser()
    p2.feed(corrupt(sentence(RMC)).encode())
    check("checksum_rejected", p2.stats["checksum_error"] == 1)
    check("checksum_not_fresh", not p2.fix.fresh)

    p3 = NmeaParser()
    p3.feed(b"$GPGGA,123519,\xff\xfe,N,0,E,1,1,1,1,M,1,M,,*00\r\n")
    check("high_byte_survived_no_fix", p3.fix.latitude_e5 is None and not p3.fix.fresh)
    check("stats_counters", p.stats["seen"] == 3 and p.stats["rmc"] == 2)

    p4 = NmeaParser()
    p4.feed(sentence("GPRMC,120000,A,-inf,N,00000.0000,E,0,0,191226,,N,").encode())
    check("inf_lat_rejected", p4.fix.latitude_e5 is None)
    p5 = NmeaParser()
    p5.feed(sentence("GPRMC,120000,A,9030.0000,N,00000.0000,E,0,0,191226,,N,").encode())
    check("range_hole_rejected", p5.fix.latitude_e5 is None)
    p6 = NmeaParser()
    p6.feed(sentence("GPGGA,123519,5130.0000,N,00000.0000,E,0,00,0.9,545.4,M,46.9,M,,").encode())
    p6.feed(sentence(RMC).encode())
    check("gga_q0_contradiction_not_fresh", not p6.fix.fresh)

    failed = 0
    for _name, ok in _results:
        if not ok:
            failed += 1
    print("GPS_PARSE_CHECKS", len(_results) - failed, "/", len(_results))
    return failed


_rc = main()
print("DEVICE_TEST_EXIT", _rc)
