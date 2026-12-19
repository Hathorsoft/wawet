"""Wawet board-side custom LoRa bearer — no muReticulum, no RNS, no LXMF.

Drives the SX1262 directly through the micropython-lib ``lora-sx126x`` driver
that already ships on the Heltec boards (``lib/lora``), replacing the
µReticulum LoRaInterface for the MVP. It is a dull broadcast byte link:
``send()`` and ``poll()`` move opaque frames and nothing else. Authenticity
and key pinning stay in the v2 envelope (``wawet_sec``); replay/flood guards
are a host-ingest concern, not on-device. This module deliberately adds no
second crypto path.

The bench profile mirrors the authorised 6/6 campaign: 868.3 MHz centre,
SF8 / BW125 / CR4-5, and a 5 dBm conducted cap (IR2030/1/16). Every transmit
is gated on a live-RSSI listen-before-talk probe with bounded random backoff,
because the SX1262 is half-duplex and would otherwise transmit blind into an
ongoing transmission.
"""
import os
import time

from machine import SPI, Pin
from lora import SX1262

# Bench radio profile — matches the authorised campaign config exactly.
# ``output_power`` is dBm conducted; 5 is the conservative cap (the stock
# µReticulum template ships 22 dBm — never use that). ``syncword`` 0x1424 is
# the RNode/Reticulum standard sync word. ``bw`` is the string the driver and
# the proven campaign config both use.
BENCH_CFG = {
    "freq_khz": 868300,
    "sf": 8,
    "bw": "125",
    "coding_rate": 5,
    "output_power": 5,
    "preamble_len": 8,
    "crc_en": True,
    "syncword": 0x1424,
}

# HTIT-WB32LAF (Heltec WiFi LoRa 32 V4) soldered LoRa pinout. Dedicated
# connections, no GPIO conflicts with the OLED.
PINS = {
    "spi_bus": 1,
    "sck": 9,
    "mosi": 10,
    "miso": 11,
    "cs": 8,
    "busy": 13,
    "dio1": 14,
    "reset": 12,
}
SPI_BAUDRATE = 2_000_000
TCXO_MV = 1800  # DIO3-referenced TCXO on this board
DIO2_RF_SW = True  # the driver steers the on-board RF switch through DIO2
MAX_PAYLOAD = 255  # SX1262 LoRa frame limit
LBT_MAX_MS = 2000  # bound on listen-before-talk backoff
LBT_FALLBACK_DBM = -90.0  # used if noise-floor calibration fails
# Regulatory envelope guards (IR2030/1/16). The micropython-lib driver does not
# clamp output_power itself, so these are enforced here rather than left to the
# caller: the cap and band are the only radio-compliance controls in the stack.
MAX_OUTPUT_POWER_DBM = 5  # conducted bench cap; never exceed (25 mW e.r.p. band)
FREQ_MIN_KHZ = 868000  # IR2030/1/16 authorised band lower edge
FREQ_MAX_KHZ = 868600  # IR2030/1/16 authorised band upper edge


class RadioError(RuntimeError):
    """The bearer could not initialise, transmit, or stay in RX."""


class SX1262Radio:
    """Dull RadioLink over the SX1262: raw-byte send/receive, LBT-gated TX.

    Half-duplex discipline: after every ``send()`` the radio returns to
    continuous RX, and ``poll()`` restarts RX if the modem reports it stopped,
    so a node never stays deaf. ``close()`` puts the radio to sleep.
    """

    def __init__(self, cfg=None, pins=None, lbt_max_ms=LBT_MAX_MS):
        self._cfg = dict(BENCH_CFG if cfg is None else cfg)
        self._validate_cfg()
        pin_map = dict(PINS if pins is None else pins)
        self._pins = pin_map
        self._lbt_max_ms = lbt_max_ms
        self._lbt_threshold_dbm = None  # resolved by _calibrate_lbt
        self.sent = 0
        self.received = 0
        self.crc_errors = 0
        self.lbt_waits = 0
        self.lbt_forced = 0
        self.lbt_probe_errors = 0
        self._closed = False
        self._modem = None
        self._init_with_retry()

    def _validate_cfg(self):
        """Reject configs that would breach the authorised radio envelope.

        The 5 dBm conducted cap and the IR2030/1/16 868.0-868.6 MHz band are
        the only regulatory controls in the stack; the micropython-lib driver
        does not clamp output_power itself, so a caller-supplied cfg could
        otherwise transmit a non-compliant carrier. Fail loud instead.
        """
        cfg = self._cfg
        power = cfg.get("output_power", BENCH_CFG["output_power"])
        if not isinstance(power, (int, float)) or power > MAX_OUTPUT_POWER_DBM:
            raise RadioError(
                "output_power %r exceeds the %d dBm bench/regulatory cap"
                % (power, MAX_OUTPUT_POWER_DBM)
            )
        freq = cfg.get("freq_khz", BENCH_CFG["freq_khz"])
        if not isinstance(freq, (int, float)) or not (
            FREQ_MIN_KHZ <= freq <= FREQ_MAX_KHZ
        ):
            raise RadioError(
                "freq_khz %r is outside the authorised 868.0-868.6 MHz band"
                % (freq,)
            )

    # --- initialisation ---

    def _init_with_retry(self, max_attempts=3):
        last = None
        for attempt in range(1, max_attempts + 1):
            try:
                if attempt > 1:
                    self._reset_hw()
                    time.sleep_ms(200 * attempt)
                self._open_modem()
                self._calibrate_lbt()
                return
            except Exception as exc:  # any init fault: reset and retry
                last = exc
                self._modem = None
        raise RadioError("modem init failed: %r" % (last,))

    def _reset_hw(self):
        rst = Pin(self._pins["reset"], Pin.OUT)
        rst.value(0)
        time.sleep_ms(20)
        rst.value(1)
        time.sleep_ms(50)

    def _open_modem(self):
        pins = self._pins
        spi = SPI(
            pins["spi_bus"],
            baudrate=SPI_BAUDRATE,
            sck=Pin(pins["sck"]),
            mosi=Pin(pins["mosi"]),
            miso=Pin(pins["miso"]),
        )
        kwargs = {
            "spi": spi,
            "cs": Pin(pins["cs"], Pin.OUT, value=1),
            "busy": Pin(pins["busy"], Pin.IN),
            "dio1": Pin(pins["dio1"], Pin.IN),
            "reset": Pin(pins["reset"], Pin.OUT, value=1),
            "dio2_rf_sw": DIO2_RF_SW,
            "lora_cfg": self._cfg,
        }
        if TCXO_MV is not None:
            kwargs["dio3_tcxo_millivolts"] = TCXO_MV
        self._modem = SX1262(**kwargs)
        # Surface CRC-failed packets so poll() can count them; we still drop
        # them rather than handing corrupt bytes to the envelope.
        self._modem.rx_crc_error = True
        self._modem.start_recv(continuous=True)

    def _calibrate_lbt(self):
        """Measure the local noise floor; busy threshold = floor + 6 dB.

        Runs once after init with the modem in continuous RX and nothing
        transmitting. Falls back to a fixed conservative threshold on failure.
        """
        try:
            vals = []
            for _ in range(40):
                vals.append(self._modem._cmd("B", 0x15, n_read=2)[1])
                time.sleep_ms(10)
            vals.sort()
            floor_dbm = -vals[len(vals) // 2] / 2  # median; raw = -2*dBm
            thr = floor_dbm + 6
            if thr > -60:
                thr = -60.0  # sanity clamp: never demand a -54 dBm carrier
            self._lbt_threshold_dbm = thr
        except Exception:
            self.lbt_probe_errors += 1
            self._lbt_threshold_dbm = LBT_FALLBACK_DBM

    # --- listen-before-talk ---

    def _channel_busy(self):
        thr = self._lbt_threshold_dbm
        if thr is None:
            return False
        try:
            raw = self._modem._cmd("B", 0x15, n_read=2)[1]
            return (-raw / 2) >= thr
        except Exception:
            # A failed probe reads clear so LBT can't stall TX forever, but
            # count it: silent probe failure would otherwise mean un-LBT'd TX
            # with no indication (e.g. a driver update breaking the RSSI cmd).
            self.lbt_probe_errors += 1
            return False

    def _lbt_wait(self):
        deadline = time.ticks_add(time.ticks_ms(), self._lbt_max_ms)
        waited = False
        while self._channel_busy():
            if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
                self.lbt_forced += 1
                break
            waited = True
            time.sleep_ms(15 + (os.urandom(1)[0] % 50))
        if waited:
            self.lbt_waits += 1

    # --- data path ---

    def send(self, payload):
        """Transmit one frame, then return to continuous RX. LBT-gated."""
        if self._closed:
            raise RadioError("radio is closed")
        if len(payload) > MAX_PAYLOAD:
            raise RadioError("payload exceeds the %d-byte LoRa limit" % MAX_PAYLOAD)
        self._lbt_wait()
        try:
            self._modem.send(payload)
        finally:
            # Always hand the radio back to RX, even if TX raised.
            try:
                self._modem.start_recv(continuous=True)
            except Exception:
                pass
        self.sent += 1

    def poll(self):
        """Return one received frame's bytes, or None if nothing is pending."""
        if self._closed:
            return None
        rx = self._modem.poll_recv()
        if rx is False:
            # Modem dropped out of RX; restart so we don't stay deaf.
            try:
                self._modem.start_recv(continuous=True)
            except Exception:
                pass
            return None
        if rx and rx is not True:
            if getattr(rx, "crc_error", False):
                # With rx_crc_error set the driver RETURNS bad-CRC packets
                # flagged via crc_error (it never clears valid_crc), so test
                # that field; drop corrupt bytes rather than handing them to
                # the envelope, and count them.
                self.crc_errors += 1
                return None
            self.received += 1
            return bytes(rx)
        return None

    def close(self):
        if not self._closed:
            self._closed = True
            try:
                self._modem.sleep()
            except Exception:
                pass