"""On-device GNSS acquisition test (wawet_gps) - receive-only, no RF, no flash.

A continuous 10-minute acquisition run for Trello card 06. Powers the L76K
once (VGNSS_Ctrl low, RST_GPS pulse-then-high, WAKE_UP high, settle) and then
listens on UART1 RX=GPIO39 @9600 for the whole window WITHOUT resetting the
module, tracking time-to-first-fix and reporting the diagnostics the parser
exposes: GSA fix type + satellites used, GSV satellites in view + C/N0 (max/
mean), GGA quality + HDOP. TTFF is reported twice - when the receiver first
has a position solution (quality>=1 or GSA fix_type>=2) and when the D03
``fresh`` gate first passes (RMC 'A' + coords + time, no GGA contradiction).

$GPTXT "ANTENNA OPEN" is expected and inert: the L76K carrier has an
integrated passive ceramic patch antenna, and Quectel confirms passive
antennas are not detectable (antenna detection measures VDD_RF current, which
is zero for a passive antenna), so the module reports ANTENNA OPEN by design.
It is not a fault and does not affect the fix.

Usage (from the repo root; identify the board by unique_id first):
    mpremote connect /dev/ttyACM<n> fs cp devices/drive/firmware/wawet_gps.py :
    mpremote connect /dev/ttyACM<n> fs cp devices/drive/firmware/test_gps_acquisition.py :
    mpremote connect /dev/ttyACM<n> exec "import test_gps_acquisition"
"""

import time

from machine import UART, Pin
from wawet_gps import NmeaParser

BAUD = 9600  # L76K default (confirmed on hardware 21 Dec 2026)
RX_PIN = 39  # board RX <- module TX (Heltec factory test: Serial1 RX=39, TX=38)
TX_PIN = 38  # board TX -> module RX (idles high; this test sends nothing)
CTRL_PIN = 34  # VGNSS_Ctrl - module power enable, active-LOW (P-FET gate low = on)
RST_PIN = 42  # RST_GPS - active-LOW reset; low pulse, then hold high = run
WAKE_PIN = 40  # WAKE_UP - high = force wake (low = allow sleep)
SETTLE_MS = 2000  # the L76K needs ~1 s after power-on before its first sentences
WINDOW_S = 600  # 10-minute continuous acquisition window (no re-reset)
REPORT_MS = 15000  # progress report interval


def _drive_ctrl():
    """Power the module ONCE, release reset, force wake, settle. No re-reset.

    Sequence per Heltec's WiFi_LoRa_32_V4_FactoryTest + Meshtastic heltec_v4
    (boards confirmed ESP32-S3R2 / HTIT-WB32LAF). Called once at start; the
    module then runs for the whole window without further resets.
    """
    try:
        Pin(CTRL_PIN, Pin.OUT).off()  # LOW = module powered
        rst = Pin(RST_PIN, Pin.OUT)
        rst.off()  # hold the module in reset ...
        time.sleep_ms(200)
        rst.on()  # ... then release: HIGH = run
        Pin(WAKE_PIN, Pin.OUT).on()  # force wake
        time.sleep_ms(SETTLE_MS)  # let the module settle
        return True
    except (ValueError, OSError):
        return False


def _open_uart():
    """UART on the GNSS pins: RX=39 (module TX in), TX=38 (idles high)."""
    return UART(1, baudrate=BAUD, rx=Pin(RX_PIN), tx=Pin(TX_PIN), timeout=100)


def main():
    try:
        ctrl = _drive_ctrl()
        uart = _open_uart()
    except (ValueError, OSError) as exc:
        print("ACQ_ERROR uart init failed:", exc)
        return 2
    parser = NmeaParser()
    start = time.ticks_ms()
    print("ACQ_START baud=%d rx=%d ctrl=%s window=%ds" % (BAUD, RX_PIN, ctrl, WINDOW_S))
    deadline = time.ticks_add(start, WINDOW_S * 1000)
    last_report = start
    ttff_fix_ms = None
    ttff_fresh_ms = None
    while time.ticks_diff(deadline, time.ticks_ms()) > 0:
        pending = uart.any()
        if pending:
            chunk = uart.read(min(pending, 512))
            if chunk:
                parser.feed(chunk)
        fix = parser.fix
        got_fix = fix.quality >= 1 or (fix.fix_type or 0) >= 2
        if ttff_fix_ms is None and got_fix:
            ttff_fix_ms = time.ticks_diff(time.ticks_ms(), start)
            print(
                "ACQ_TTFF_FIX ms=%d (%d.%03ds) %s"
                % (ttff_fix_ms, ttff_fix_ms // 1000, ttff_fix_ms % 1000, fix.describe())
            )
        if ttff_fresh_ms is None and fix.fresh:
            ttff_fresh_ms = time.ticks_diff(time.ticks_ms(), start)
            print(
                "ACQ_TTFF_FRESH ms=%d (%d.%03ds)"
                % (ttff_fresh_ms, ttff_fresh_ms // 1000, ttff_fresh_ms % 1000)
            )
        now = time.ticks_ms()
        if time.ticks_diff(now, last_report) >= REPORT_MS:
            last_report = now
            elapsed = time.ticks_diff(now, start) // 1000
            print(
                "ACQ_PROGRESS t=%ds seen=%d gsa=%d gsv=%d vtg=%d "
                "fix_type=%s sv_in=%d sv_used=%d cn0max=%s cn0avg=%s "
                "hdop=%s q=%d fresh=%s"
                % (
                    elapsed,
                    parser.stats["seen"],
                    parser.stats["gsa"],
                    parser.stats["gsv"],
                    parser.stats["vtg"],
                    fix.fix_type,
                    fix.sv_in_view,
                    fix.sv_used,
                    fix.cn0_max,
                    fix.cn0_avg,
                    fix.hdop,
                    fix.quality,
                    fix.fresh,
                )
            )
    stats = parser.stats
    fix = parser.fix
    elapsed = time.ticks_diff(time.ticks_ms(), start) // 1000
    print(
        "ACQ_STATS seen=%d gga=%d rmc=%d zda=%d gsa=%d gsv=%d vtg=%d other=%d"
        % (
            stats["seen"],
            stats["gga"],
            stats["rmc"],
            stats["zda"],
            stats["gsa"],
            stats["gsv"],
            stats["vtg"],
            stats["other"],
        )
    )
    print(
        "ACQ_ERRORS checksum=%d malformed=%d parse_error=%d overflow=%d"
        % (
            stats["checksum_error"],
            stats["malformed"],
            stats["parse_error"],
            stats["line_overflow"],
        )
    )
    if ttff_fix_ms is None:
        print("ACQ_TTFF_FIX none (no receiver fix in %ds - check sky view)" % elapsed)
    else:
        print(
            "ACQ_TTFF_FIX_FINAL ms=%d (%d.%03ds)"
            % (ttff_fix_ms, ttff_fix_ms // 1000, ttff_fix_ms % 1000)
        )
    if ttff_fresh_ms is None:
        print("ACQ_TTFF_FRESH none (D03 fresh gate not passed in %ds)" % elapsed)
    else:
        print(
            "ACQ_TTFF_FRESH_FINAL ms=%d (%d.%03ds)"
            % (ttff_fresh_ms, ttff_fresh_ms // 1000, ttff_fresh_ms % 1000)
        )
    print("ACQ_FIX " + fix.describe())
    print(
        "ACQ_DIAG fix_type=%s sv_used=%d sv_in_view=%d cn0_max=%s "
        "cn0_avg=%s pdop=%s vdop=%s speed_knots=%s course_true=%s "
        "quality=%d hdop=%s satellites=%d"
        % (
            fix.fix_type,
            fix.sv_used,
            fix.sv_in_view,
            fix.cn0_max,
            fix.cn0_avg,
            fix.pdop,
            fix.vdop,
            fix.speed_knots,
            fix.course_true,
            fix.quality,
            fix.hdop,
            fix.satellites,
        )
    )
    for line in parser.recent:
        print("ACQ_RAW " + line)
    print("ACQ_DONE window=%ds" % elapsed)
    return 0


_rc = main()
print("DEVICE_TEST_EXIT", _rc)
