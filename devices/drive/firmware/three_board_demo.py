"""Explicitly started stationary A04 bench runner for the Heltec boards."""

import time

from wawet_app import DriveApp, Fix
from wawet_sec import KeyPair, KeyRegistry
from wawet_ui import DriveUI

REPORT_TTL = 15
REPORT_RADIUS = 1500
POSITIONS = {
    "A": (5200100, 0, 0),
    "A_stale": (5200100, 0, 0),
    "B": (5200000, 0, 0),
    "C_opposite": (5200000, 0, 18000),
    "C_far": (5197000, 0, 0),
}


class FixtureLocation:
    def __init__(self, role):
        self.current = Fix(*POSITIONS[role], fresh=role != "A_stale")

    def fix(self):
        return self.current


class LoggedDisplay:
    def __init__(self, oled, clock):
        self.oled = oled
        self.clock = clock

    def show(self, *lines):
        self.oled.show(*lines)
        print("OLED", self.clock(), *lines)


def demo_identity():
    """Return a public fixture credential and its registry for this campaign."""
    key = KeyPair(b"wawet-demo-v1!!!", bytes(range(32)))
    registry = KeyRegistry()
    registry.pin(key.key_id, key.secret)
    return key, registry


def run(role, *, transmit=False, seconds=90):
    """Poll for a bounded window. Only an explicitly armed A can transmit."""
    if role not in POSITIONS or seconds <= 0:
        raise ValueError("select a demo role and positive runtime")
    if transmit and role != "A":
        raise ValueError("only A may be armed")

    from machine import Pin
    from wawet_display import OledDisplay
    from wawet_lora import BENCH_CFG, SX1262Radio

    start = time.ticks_ms()

    # Use elapsed time for the UI, and a synchronized board RTC for event age.
    def elapsed():
        return time.ticks_diff(time.ticks_ms(), start) / 1000

    key, registry = demo_identity()
    pin = Pin(0, Pin.IN, Pin.PULL_UP)
    display = LoggedDisplay(OledDisplay(), time.time)
    radio = SX1262Radio(BENCH_CFG)
    app = DriveApp(radio, registry, key, time.time, FixtureLocation(role))
    try:
        ui = DriveUI(
            app,
            lambda: (transmit or role == "A_stale") and pin.value() == 0,
            display,
            elapsed,
            report_ttl=REPORT_TTL,
            report_radius=REPORT_RADIUS,
        )
        print("READY", role, "armed", transmit, "time", time.time())
        while elapsed() < seconds:
            ui.step()
            time.sleep_ms(20)
    finally:
        app.close()
        print("RESULT", role, app.metrics)
        display.show("Bench finished")
