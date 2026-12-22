"""Board relevance follows movement, fix validity, and expiry."""

import unittest

from test_wawet_app_host import FakeRadio, _load

appmod, proto, _ = _load()


class Location:
    def fix(self):
        return self.current


class RelevanceTests(unittest.TestCase):
    def test_fix_motion_and_expiry(self):
        now = [1000]
        location = Location()
        location.current = appmod.Fix(0, 0, 0)
        app = appmod.DriveApp(FakeRadio(), None, None, lambda: now[0], location)
        event = proto.RoadEvent(b"a" * 16, 1, 1000, 0, 0, 1000, 60, 5000)
        app.events[event.event_id] = (event, b"", 1000)
        self.assertEqual(app.relevant_alerts(), [event])
        location.current = appmod.Fix(0, 0, 18000)
        self.assertEqual(app.relevant_alerts(), [])
        location.current = appmod.Fix(0, 0, None)
        self.assertEqual(app.relevant_alerts(), [])
        location.current = appmod.Fix(0, 0, 0, fresh=False)
        self.assertEqual(app.relevant_alerts(), [])
        self.assertEqual(app.alerts(), [event])
        now[0] = 1060
        self.assertEqual(app.relevant_alerts(), [])


if __name__ == "__main__":
    unittest.main()
