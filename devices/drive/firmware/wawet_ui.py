"""Portable polling UI for the experimental standalone Drive."""


class DriveUI:
    """Poll a pressed-state callable and render to an SSD1306-style display.

    The clock returns monotonic seconds. A press must remain stable for the
    debounce interval and is reported once until a stable release.
    """

    def __init__(
        self,
        app,
        button,
        display,
        clock,
        debounce_seconds=0.05,
        feedback_seconds=3,
        report_ttl=900,
        report_radius=5000,
    ):
        self.app = app
        self.button = button
        self.display = display
        self.clock = clock
        self.debounce_seconds = debounce_seconds
        self.feedback_seconds = feedback_seconds
        self.report_ttl = report_ttl
        self.report_radius = report_radius
        self._raw = bool(button())
        self._stable = self._raw
        self._changed = clock()
        self._feedback = None
        self._feedback_until = 0
        self._lines = None

    def step(self):
        self.app.step()
        now = self.clock()
        pressed = bool(self.button())
        if pressed != self._raw:
            self._raw = pressed
            self._changed = now
        if self._stable != self._raw and now - self._changed >= self.debounce_seconds:
            self._stable = self._raw
            if self._stable:
                try:
                    event = self.app.report(ttl=self.report_ttl, radius=self.report_radius)
                except (OSError, RuntimeError):
                    self._feedback = "Send failed"
                else:
                    self._feedback = "Report sent" if event is not None else "No fix: withheld"
                self._feedback_until = self.clock() + self.feedback_seconds
        alerts = self.app.relevant_alerts()
        if self._feedback is not None and self.clock() < self._feedback_until:
            lines = ("Wawet Drive", self._feedback)
        elif alerts:
            lines = ("Wawet Drive", "Hazard ahead")
        else:
            lines = ("Wawet Drive", "No alerts")
        if lines != self._lines:
            self.display.show(*lines)
            self._lines = lines
