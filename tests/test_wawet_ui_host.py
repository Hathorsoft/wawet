"""Host checks for the polling button and OLED controller."""

import sys
import unittest
from importlib import import_module

from test_wawet_app_host import _FIRMWARE, FakeRadio, _load

app_module, _, _ = _load()
sys.path.insert(0, _FIRMWARE)
try:
    DriveUI = import_module("wawet_ui").DriveUI
    demo = import_module("three_board_demo")
finally:
    sys.path.remove(_FIRMWARE)


class App:
    def __init__(self):
        self.sent = 0
        self.result = object()
        self.alerts = []
        self.steps = 0

    def step(self):
        self.steps += 1

    def report(self, **kwargs):
        self.sent += 1
        return self.result

    def relevant_alerts(self):
        return self.alerts


class Display:
    def show(self, *lines):
        self.lines = lines


class UITest(unittest.TestCase):
    def test_press_debounce_feedback_and_alert_expiry(self):
        app, display = App(), Display()
        state = {"time": 0, "pressed": False}
        ui = DriveUI(app, lambda: state["pressed"], display, lambda: state["time"])
        ui.step()
        state["pressed"] = True
        ui.step()
        state["time"] = 0.1
        ui.step()
        self.assertEqual(app.sent, 1)
        self.assertIn("Report sent", display.lines)
        ui.step()
        self.assertEqual(app.sent, 1)
        app.alerts = [object()]
        state["time"] = 4
        ui.step()
        self.assertIn("Hazard ahead", display.lines)
        app.alerts = []
        ui.step()
        self.assertIn("No alerts", display.lines)
        state["pressed"] = False
        ui.step()
        state["time"] = 4.1
        ui.step()
        app.result = None
        state["pressed"] = True
        ui.step()
        state["time"] = 4.2
        ui.step()
        self.assertEqual(app.sent, 2)
        self.assertIn("No fix: withheld", display.lines)


    def test_three_board_report_relevance_and_expiry(self):
        state = {"time": 1000, "pressed": False}
        key, registry = demo.demo_identity()
        roles = ("A", "B", "C_opposite")
        radios = [FakeRadio() for _ in roles]
        displays = [Display() for _ in roles]
        locations = [demo.FixtureLocation(role) for role in roles]

        def clock():
            return state["time"]

        buttons = (lambda: state["pressed"], lambda: False, lambda: False)
        apps = [
            app_module.DriveApp(radio, registry, key, lambda: int(clock()), location)
            for radio, location in zip(radios, locations, strict=True)
        ]
        uis = [
            DriveUI(
                app,
                button,
                display,
                clock,
                report_ttl=demo.REPORT_TTL,
                report_radius=demo.REPORT_RADIUS,
            )
            for app, button, display in zip(apps, buttons, displays, strict=True)
        ]
        sender, nearby, other = uis
        state["pressed"] = True
        sender.step()
        state["time"] = 1000.1
        sender.step()
        state["time"] = 1001
        sender.step()
        self.assertEqual(len(radios[0].sent), 1)
        self.assertIn("Report sent", displays[0].lines)

        payload = radios[0].sent[0]
        for radio in radios[1:]:
            radio.queued.append(payload)
        nearby.step()
        other.step()
        self.assertIn("Hazard ahead", displays[1].lines)
        self.assertIn("No alerts", displays[2].lines)
        self.assertEqual(apps[2].metrics["received"], 1)
        locations[2].current = demo.FixtureLocation("C_far").current
        other.step()
        self.assertIn("No alerts", displays[2].lines)
        locations[2].current = demo.FixtureLocation("B").current
        other.step()
        self.assertIn("Hazard ahead", displays[2].lines)

        radios[1].queued.append(payload)
        nearby.step()
        self.assertEqual(apps[1].metrics["duplicate"], 1)
        state["time"] = 1000 + demo.REPORT_TTL
        nearby.step()
        self.assertIn("No alerts", displays[1].lines)
        radios[1].queued.append(payload)
        nearby.step()
        self.assertEqual(apps[1].metrics["expired"], 1)
        self.assertIn("No alerts", displays[1].lines)

        state["pressed"] = False
        sender.step()
        state["time"] += 1
        sender.step()
        locations[0].current = demo.FixtureLocation("A_stale").current
        state["pressed"] = True
        sender.step()
        state["time"] += 1
        sender.step()
        self.assertEqual(len(radios[0].sent), 1)
        self.assertIn("No fix: withheld", displays[0].lines)
