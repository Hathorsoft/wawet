"""Minimal SSD1306 128x64 OLED driver for the Heltec WiFi LoRa 32 V3 bench board.

Board code (machine/framebuf imports) - untyped by design, no RF. The V3 OLED
is powered from Vext (GPIO36 driven LOW = on) on I2C SDA=GPIO17, SCL=GPIO18
with reset on GPIO21 at address 0x3C - bench-verified 21 Dec 2026: 0x3C ACKs
only after Vext is driven low, the bus is dead otherwise (that is why a blind
I2C scan of the "obvious" pins finds nothing). The pairing harness shows the
LE-SC numeric-comparison number here for the owner to compare against the
phone's dialog before pressing the Drive button (R3-04 per-pairing owner
confirmation).
"""

import time

import framebuf
from machine import I2C, Pin

VEXT_PIN = 36
RST_PIN = 21
SDA_PIN = 17
SCL_PIN = 18
ADDR = 0x3C
WIDTH = 128
HEIGHT = 64
PAGE_COUNT = HEIGHT // 8


class OledDisplay:
    """SSD1306 in page-addressing mode with a MONO_VLSB framebuffer."""

    def __init__(self, sda=SDA_PIN, scl=SCL_PIN, addr=ADDR, i2c_id=0, freq=100000):
        self._addr = addr
        # Vext on: the OLED bus is dead until GPIO36 is driven low (V3 quirk).
        self._vext = Pin(VEXT_PIN, Pin.OUT, value=0)
        time.sleep_ms(50)
        # Hardware reset pulse (active low).
        rst = Pin(RST_PIN, Pin.OUT, value=1)
        time.sleep_ms(10)
        rst.value(0)
        time.sleep_ms(10)
        rst.value(1)
        time.sleep_ms(50)
        self._i2c = I2C(i2c_id, sda=Pin(sda), scl=Pin(scl), freq=freq)
        self._buf = bytearray(WIDTH * PAGE_COUNT)
        self._fb = framebuf.FrameBuffer(self._buf, WIDTH, HEIGHT, framebuf.MONO_VLSB)
        self._init_controller()
        self.clear()

    def _cmd(self, *cmds):
        # Control byte 0x00: the following bytes are commands (init + page setup).
        payload = bytearray((0x00,))
        for c in cmds:
            payload.append(c)
        self._i2c.writeto(self._addr, payload)

    def _init_controller(self):
        self._cmd(0xAE)  # display off
        self._cmd(0xD5, 0x80)  # clock divide / oscillator frequency
        self._cmd(0xA8, 0x3F)  # multiplex ratio = 64
        self._cmd(0xD3, 0x00)  # no display offset
        self._cmd(0x40)  # display start line = 0
        self._cmd(0x8D, 0x14)  # charge pump: enable
        self._cmd(0x20, 0x02)  # memory addressing mode: page
        self._cmd(0xA1)  # segment remap
        self._cmd(0xC8)  # COM scan direction: remapped
        self._cmd(0xDA, 0x12)  # COM pins: alternative common pad configuration
        self._cmd(0x81, 0xCF)  # contrast
        self._cmd(0xD9, 0xF1)  # pre-charge period
        self._cmd(0xDB, 0x40)  # VCOMH deselect level
        self._cmd(0xA4)  # output follows RAM content
        self._cmd(0xA6)  # non-inverted
        self._cmd(0xAF)  # display on

    def _flush(self):
        # Page addressing: for each of the 8 pages set page + column 0, then
        # stream 128 data bytes (control byte 0x40 = GRAM data).
        for page in range(PAGE_COUNT):
            self._cmd(0xB0 | page, 0x00, 0x10)
            start = page * WIDTH
            self._i2c.writeto(self._addr, bytearray((0x40,)) + self._buf[start : start + WIDTH])

    def clear(self):
        for i in range(len(self._buf)):
            self._buf[i] = 0
        self._flush()

    def text(self, s, x=0, y=0):
        self._fb.text(s, x, y, 1)

    def show(self, *lines):
        """Draw text lines (built-in 8x8 font, white on black) top-down."""
        self.clear()
        y = 0
        for line in lines:
            self._fb.text(line, 0, y, 1)
            y += 10
        self._flush()
