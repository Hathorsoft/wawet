"""On-device GPS bench spike (wawet_gps) - receive-only, no RF, no flash.

Runs under mpremote with the Lobamop L76K carrier on the Heltec V4's SH1.25-8
GNSS interface: module TX -> board GPIO38 (board RX), GND, 3V3. VGNSS_Ctrl
(GPIO34) is driven high as a best-effort module power enable. GPIO39 (board
TX) is reserved and never written - this spike only listens, so it needs no
RF authorisation and is not a flash.

Baud 9600 is the L76K default (Quectel hardware design). If every sentence
fails checksum, the module may ship at another rate (38400/115200) - edit
BAUD below and re-run.

The harness works as a dry run with nothing connected: it reports zero
sentences (or UART noise) and completes with exit 0 - the spike's purpose is
observation, not pass/fail. Real evidence (TTFF, fix validity, sentence mix,
accuracy) comes from bench runs recorded against Trello card 06.

Usage (from the repo root; identify the board by unique_id first):
    mpmote connect /dev/ttyACM<n> fs cp devices/drive/firmware/wawet_gps.py :
    mpmote connect /dev/ttyACM<n> fs cp devices/drive/firmware/test_gps_spike.py :
    mpmote connect /dev/ttyACM<n> exec "import test_gps_spike"
"""

import time

from machine import UART, Pin
from wawet_gps import NmeaParser

BAUD = 9600  # L76K default; change if every sentence fails checksum
RX_PIN = 38  # board GPS_RX (J3 / GNSS connector) <- module TX
TX_PIN = 39  # board GPS_TX - reserved, never driven (receive-only spike)
CTRL_PIN = 34  # VGNSS_Ctrl - best-effort module power enable
WINDOW_S = 45  # covers vendor cold-start TTFF (~30 s) plus margin
REPORT_MS = 5000  # progress report interval


def _drive_ctrl():
    """Best-effort VGNSS_Ctrl high (module power enable); False if unavailable."""
    try:
        pin = Pin(CTRL_PIN, Pin.OUT)
        pin.on()
        return True
    except (ValueError, OSError):
        return False


def _open_uart():
    """Receive-only UART on the GNSS pins (rx-only; the tx pin is never driven)."""
    try:
        return UART(1, baudrate=BAUD, rx=Pin(RX_PIN), timeout=100)
    except (ValueError, OSError):
        # Some firmware builds want an explicit tx pin even when unused.
        return UART(1, baudrate=BAUD, tx=Pin(TX_PIN), rx=Pin(RX_PIN), timeout=100)


def main():
    try:
        ctrl = _drive_ctrl()
        uart = _open_uart()
    except (ValueError, OSError) as exc:
        print("GPS_SPIKE_ERROR uart init failed:", exc)
        return 2
    parser = NmeaParser()
    print("GPS_SPIKE_START baud=%d rx=%d ctrl=%s window=%ds" % (BAUD, RX_PIN, ctrl, WINDOW_S))
    deadline = time.ticks_add(time.ticks_ms(), WINDOW_S * 1000)
    last_report = time.ticks_ms()
    while time.ticks_diff(deadline, time.ticks_ms()) > 0:
        pending = uart.any()
        if pending:
            chunk = uart.read(min(pending, 512))
            if chunk:
                parser.feed(chunk)
        now = time.ticks_ms()
        if time.ticks_diff(now, last_report) >= REPORT_MS:
            last_report = now
            print(
                "... seen=%d bad=%d fix=%s"
                % (parser.stats["seen"], parser.stats["checksum_error"], parser.fix.describe())
            )
    stats = parser.stats
    print(
        "GPS_SPIKE_STATS seen=%d gga=%d rmc=%d zda=%d other=%d"
        % (stats["seen"], stats["gga"], stats["rmc"], stats["zda"], stats["other"])
    )
    print(
        "GPS_SPIKE_ERRORS checksum=%d malformed=%d parse_error=%d overflow=%d"
        % (
            stats["checksum_error"],
            stats["malformed"],
            stats["parse_error"],
            stats["line_overflow"],
        )
    )
    print("GPS_SPIKE_FIX " + parser.fix.describe())
    for line in parser.recent:
        print("GPS_SPIKE_RAW " + line)
    print("GPS_SPIKE_DONE")
    return 0


_rc = main()
print("DEVICE_TEST_EXIT", _rc)
