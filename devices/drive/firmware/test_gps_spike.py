"""On-device GPS bench spike (wawet_gps) - receive-only, no RF, no flash.

Runs under mpremote with the Lobamop L76K carrier on the Heltec V4.3's
SH1.25-8 GNSS interface (boards confirmed ESP32-S3R2 / HTIT-WB32LAF): the
module TX lands on board GPIO39 (board RX) and the board TX net is GPIO38 -
the datasheet's GNSS_RX/GNSS_TX labels are module-pin perspective (Heltec's
WiFi_LoRa_32_V4_FactoryTest reads Serial1 on RX=39/TX=38). Bring-up per the
factory test + Meshtastic heltec_v4: VGNSS_Ctrl (GPIO34) low = power on,
RST_GPS (GPIO42) low pulse then high = run, WAKE_UP (GPIO40) high = force
wake, ~2 s settle. The spike emits no radio RF and is not a flash.

Baud 9600 is the L76K default (Quectel hardware design). If every sentence
fails checksum, the module may ship at another rate (38400/115200) - edit
BAUD below and re-run.

The harness works as a dry run with nothing connected: it reports zero
sentences (or UART noise) and completes with exit 0 - the spike's purpose is
observation, not pass/fail. Real evidence (TTFF, fix validity, sentence mix,
accuracy) comes from bench runs recorded against Trello card 06.

Usage (from the repo root; identify the board by unique_id first):
    mpremote connect /dev/ttyACM<n> fs cp devices/drive/firmware/wawet_gps.py :
    mpremote connect /dev/ttyACM<n> fs cp devices/drive/firmware/test_gps_spike.py :
    mpremote connect /dev/ttyACM<n> exec "import test_gps_spike"
"""

import time

from machine import UART, Pin
from wawet_gps import NmeaParser

BAUD = 9600  # L76K default (confirmed on hardware 21 Dec 2026)
RX_PIN = 39  # board RX <- module TX (Heltec factory test: Serial1 RX=39, TX=38)
TX_PIN = 38  # board TX -> module RX (idles high; this spike sends nothing)
CTRL_PIN = 34  # VGNSS_Ctrl - module power enable, active-LOW (P-FET gate low = on)
RST_PIN = 42  # RST_GPS - active-LOW reset; low pulse, then hold high = run
WAKE_PIN = 40  # WAKE_UP - high = force wake (low = allow sleep)
SETTLE_MS = 2000  # the L76K needs ~1 s after power-on before its first sentences
WINDOW_S = 45  # covers vendor cold-start TTFF (~30 s) plus margin
REPORT_MS = 5000  # progress report interval


def _drive_ctrl():
    """Power the module, release reset, force wake, then settle.

    Sequence per Heltec's WiFi_LoRa_32_V4_FactoryTest and Meshtastic's
    heltec_v4 variant (boards confirmed ESP32-S3R2 / HTIT-WB32LAF):
    VGNSS_Ctrl (GPIO34) low = AO3401A P-FET gate on = port powered;
    RST_GPS (GPIO42) pulsed low 200 ms then held high = run (active-LOW
    reset); WAKE_UP (GPIO40) high = force wake; then settle before the
    module's first sentences.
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
    if stats["seen"] == 0:
        print(
            "GPS_SPIKE_HINT no sentences: check module TX->GPIO39 wiring and seating "
            "(the 8-pin adapter must map the module pins to the SH1.25-8 connector), "
            "module power (VGNSS_Ctrl GPIO34 active-LOW), reset/wake (GPIO42 high = "
            "run, GPIO40 high = force wake), and baud (9600/38400/115200)."
        )
    for line in parser.recent:
        print("GPS_SPIKE_RAW " + line)
    print("GPS_SPIKE_DONE")
    return 0


_rc = main()
print("DEVICE_TEST_EXIT", _rc)
