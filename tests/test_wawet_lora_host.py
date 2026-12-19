"""Host-side tests for the board LoRa bearer (``wawet_lora.py``) under CPython.

The firmware normally runs on a Heltec board against the micropython-lib
``lora`` driver. These tests import the module with stubbed ``machine``,
``lora`` and MicroPython ``time`` modules plus a fake modem, so the
poll/send/LBT/config state machine is exercised in CI without hardware.

The stubs follow the *documented* driver API: with ``rx_crc_error`` set, the
driver returns bad-CRC packets flagged via ``crc_error`` (it never clears a
``valid_crc`` attribute). Writing the stub against that contract is what
exposes a poll() path that checks the wrong field.
"""

import importlib.util
import os
import sys
import types
import unittest

_FIRMWARE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "devices",
    "drive",
    "firmware",
)


class _Rx:
    """Stand-in for the driver's RxPacket: ``bytes()`` plus a ``crc_error``."""

    def __init__(self, data: bytes, crc_error: bool = False) -> None:
        self._data = data
        self.crc_error = crc_error

    def __bytes__(self) -> bytes:
        return self._data


def _load_bearer():
    """Import ``wawet_lora.py`` with MicroPython fakes injected into sys.modules.

    Returns the freshly executed module. The fakes are removed from
    ``sys.modules`` afterwards; the bearer keeps its own references, so the
    fake clock/modem stay live for the tests while the real ``time`` is
    restored for everything else.
    """
    fake_time = types.ModuleType("time")
    clock = {"now": 0}

    def sleep_ms(ms):
        clock["now"] += ms

    fake_time.sleep_ms = sleep_ms
    fake_time.ticks_ms = lambda: clock["now"]
    fake_time.ticks_add = lambda start, delta: start + delta
    fake_time.ticks_diff = lambda a, b: a - b

    fake_machine = types.ModuleType("machine")

    class Pin:
        OUT = "out"
        IN = "in"

        def __init__(self, *args, **kwargs):
            pass

        def value(self, v=None):
            return None

    class SPI:
        def __init__(self, *args, **kwargs):
            pass

    fake_machine.Pin = Pin
    fake_machine.SPI = SPI

    fake_lora = types.ModuleType("lora")

    class SX1262:
        """Fake modem mirroring the documented lora-sx126x surface."""

        def __init__(self, **kwargs):
            self.lora_cfg = kwargs.get("lora_cfg")
            self.rx_crc_error = False
            self._rx = []
            self._recv = False
            self.sent = []
            self.slept = False
            self.cmd_raw = 180  # ~ -90 dBm: a clear channel
            self.cmd_raises = False

        def start_recv(self, continuous=False, **kwargs):
            self._recv = True

        def poll_recv(self):
            if self._rx:
                return self._rx.pop(0)
            return True if self._recv else False

        def send(self, payload):
            self.sent.append(bytes(payload))

        def sleep(self):
            self.slept = True

        def _cmd(self, cmd, reg, **kwargs):
            if self.cmd_raises:
                raise RuntimeError("cmd failed")
            return (0, self.cmd_raw)

    fake_lora.SX1262 = SX1262

    names = ("time", "machine", "lora")
    saved = {name: sys.modules.get(name) for name in names}
    sys.modules["time"] = fake_time
    sys.modules["machine"] = fake_machine
    sys.modules["lora"] = fake_lora
    try:
        spec = importlib.util.spec_from_file_location(
            "wawet_lora_host_test",
            os.path.join(_FIRMWARE, "wawet_lora.py"),
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        for name, original in saved.items():
            if original is not None:
                sys.modules[name] = original
            else:
                sys.modules.pop(name, None)
    return module


class BearerConfigTest(unittest.TestCase):
    """Regulatory-envelope guards run before any radio hardware is touched."""

    @classmethod
    def setUpClass(cls):
        cls.module = _load_bearer()

    def _radio(self, **overrides):
        cfg = dict(self.module.BENCH_CFG)
        cfg.update(overrides)
        return self.module.SX1262Radio(cfg=cfg)

    def test_oversize_output_power_is_rejected(self):
        with self.assertRaises(self.module.RadioError):
            self._radio(output_power=22)

    def test_out_of_band_frequency_is_rejected(self):
        with self.assertRaises(self.module.RadioError):
            self._radio(freq_khz=433000)

    def test_compliant_cfg_is_accepted(self):
        radio = self._radio()
        self.assertIsNotNone(radio._modem)
        radio.close()


class BearerDataPathTest(unittest.TestCase):
    """The poll/send/close state machine against a fake modem."""

    @classmethod
    def setUpClass(cls):
        cls.module = _load_bearer()

    def setUp(self):
        self.radio = self.module.SX1262Radio()
        self.modem = self.radio._modem

    def tearDown(self):
        self.radio.close()

    def test_crc_error_packet_is_dropped_and_counted(self):
        self.modem._rx.append(_Rx(b"corrupt", crc_error=True))
        self.assertIsNone(self.radio.poll())
        self.assertEqual(self.radio.crc_errors, 1)
        self.assertEqual(self.radio.received, 0)

    def test_good_packet_is_returned_and_counted(self):
        self.modem._rx.append(_Rx(b"payload"))
        self.assertEqual(self.radio.poll(), b"payload")
        self.assertEqual(self.radio.received, 1)
        self.assertEqual(self.radio.crc_errors, 0)

    def test_oversize_payload_is_rejected(self):
        with self.assertRaises(self.module.RadioError):
            self.radio.send(b"x" * (self.module.MAX_PAYLOAD + 1))

    def test_payload_at_mtu_is_sent(self):
        self.radio.send(b"x" * self.module.MAX_PAYLOAD)
        self.assertEqual(self.modem.sent[-1], b"x" * self.module.MAX_PAYLOAD)

    def test_poll_restarts_rx_when_modem_drops(self):
        self.modem._recv = False
        self.assertIsNone(self.radio.poll())
        self.assertTrue(self.modem._recv)

    def test_lbt_probe_error_is_counted(self):
        self.modem.cmd_raises = True
        self.assertFalse(self.radio._channel_busy())
        self.assertGreaterEqual(self.radio.lbt_probe_errors, 1)

    def test_close_is_idempotent_and_sleeps(self):
        self.radio.close()
        self.radio.close()
        self.assertTrue(self.modem.slept)


if __name__ == "__main__":
    unittest.main()
