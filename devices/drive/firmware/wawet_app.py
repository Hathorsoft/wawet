"""Wawet Drive app core - the board-side event loop over the LoRa bearer.

This is the A04 Standalone Drive integration core: it pulls frames from the
SX1262 bearer (``wawet_lora.SX1262Radio``), verifies each against the pinned
key registry over the v2 authenticated envelope (``wawet_sec``), applies the
ingest guards modelled on ``packages/wawet/vehicle.py`` (rate limit, expiry,
future-dated, duplicate, capacity), and stores what survives. Reporting builds
a v1 ``RoadEvent`` from the location seam + clock, signs it, and sends the v2
frame.

The bearer is a *pull* interface (``radio.poll()``), so the app is a poll loop
rather than the host transport's subscribe/push model. Hardware still blocked
behind A04 prerequisites sits behind injected seams so this core stays
host-testable (``tests/test_wawet_app_host.py``) and runs on the board against
real peripherals:

* ``location`` - a ``LocationProvider`` (``fix()``); the seam is deliberately
  agnostic. Card 06 is settled (ADR 0012, clarified 22 December 2026): the
  Drive uses both onboard GNSS and phone location and adopts the best available
  fix - see ``wawet_location.py`` (``LocationSelector`` over
  ``GnssLocationProvider``/``PhoneLocationProvider``), which plugs into this
  seam with no app-core edit. ``NoLocation`` is the default: with no fresh fix
  a report is withheld, never invented (requirement D03).
* The prototype tactile UI consumes this core through ``report()`` and
  ``relevant_alerts()``. Final tactile and power design remain under cards 10
  and 11. BLE pairing/ownership
  (card 16) is no longer unsettled: it has its own authenticated policy core
  (``wawet_pairing``, ADR 0013/0014), kept separate from this LoRa app core.

On-device authenticity is mandatory: a frame that fails the v2 signature or
key-pin check is rejected, not stored behind a soft "unauthenticated" flag the
way the host ``Vehicle`` treats an unauthenticated delivery. Limits (capacity,
receive rate) are provisional device defaults to be tuned against the D08
flood/expiry work. No crypto happens here: the envelope (``wawet_sec``) owns
authenticity; replay/flood guards are a host-ingest concern, absent on-device.
"""

import math
from os import urandom

from wawet_proto import ProtocolError, RoadEvent
from wawet_sec import IntegrityError, decode_signed, encode_signed, sign_event, verify_signed


class Fix:
    """One location/time reading from the location seam.

    Provisional shape: card 06 (GNSS vs phone) settles what a real fix carries
    (accuracy, age, source). ``fresh`` is the D03 gate - a stale or uncertain
    fix must not produce a report.
    """

    __slots__ = ("latitude_e5", "longitude_e5", "heading_cdeg", "fresh")

    def __init__(self, latitude_e5, longitude_e5, heading_cdeg=None, fresh=True):
        self.latitude_e5 = latitude_e5
        self.longitude_e5 = longitude_e5
        self.heading_cdeg = heading_cdeg
        self.fresh = fresh


class NoLocation:
    """Default location seam: always reports no fix.

    With this seam a Drive unit still receives and stores verified events but
    withholds its own reports (D03: never invent location from stale data).
    """

    def fix(self):
        return None


class DriveApp:
    """The standalone Drive event loop: verify-in, signed-out, bounded store.

    ``radio`` is any bearer exposing ``poll()``/``send()``/``close()`` (the
    board injects ``wawet_lora.SX1262Radio``); ``registry`` and ``key`` are the
    v2 trust anchor and this unit's signing identity; ``clock`` is a callable
    returning the current Unix time in seconds.
    """

    def __init__(
        self,
        radio,
        registry,
        key,
        clock,
        location=None,
        capacity=64,
        receive_limit=60,
        window_seconds=60,
        max_future_seconds=30,
    ):
        if capacity < 1 or receive_limit < 1 or window_seconds < 1 or max_future_seconds < 0:
            raise ValueError(
                "positive capacity/receive_limit/window and non-negative max_future_seconds"
            )
        self.radio = radio
        self.registry = registry
        self.key = key
        self.clock = clock
        self.location = location if location is not None else NoLocation()
        self.capacity = capacity
        self.receive_limit = receive_limit
        self.window_seconds = window_seconds
        self.max_future_seconds = max_future_seconds
        self.events = {}  # event_id -> (event, payload, received_at)
        self.metrics = {}  # guard name -> count
        self._window_start = clock()
        self._window_count = 0
        self._closed = False

    def _metric(self, name):
        self.metrics[name] = self.metrics.get(name, 0) + 1

    def prune(self):
        """Drop expired events (D08: stale events expire)."""
        now = self.clock()
        for event_id in list(self.events.keys()):
            if self.events[event_id][0].expired(now):
                del self.events[event_id]

    def step(self):
        """Pull one frame off the bearer and ingest it.

        Returns the ingested ``RoadEvent`` or None (no frame, rejected, or a
        transient bearer fault - the poll loop stays alive and counts it).
        """
        if self._closed:
            return None
        try:
            frame = self.radio.poll()
        except Exception:  # transient bearer fault: count it, keep the loop alive
            self._metric("poll_error")
            return None
        if frame is None:
            return None
        return self.ingest(frame)

    def ingest(self, payload):
        """Verify + guard one received frame; store it only if it passes.

        Returns the verified ``RoadEvent`` or None. Mirrors ``Vehicle.receive``
        in packages/wawet/vehicle.py, but authenticity is enforced here via the
        v2 envelope rather than a delivery flag. Inert once the app is closed.
        """
        if self._closed:
            return None
        now = self.clock()
        if now - self._window_start >= self.window_seconds:
            self._window_start, self._window_count = now, 0
        self._window_count += 1
        if self._window_count > self.receive_limit:
            self._metric("rate_limited")
            return None
        self.prune()
        try:
            signed = decode_signed(payload)
        except ProtocolError:
            self._metric("invalid")
            return None
        try:
            verify_signed(signed, self.registry)
        except IntegrityError:
            self._metric("unauthenticated")
            return None
        event = signed.event
        if event.expired(now):
            self._metric("expired")
            return None
        if event.created_at > now + self.max_future_seconds:
            self._metric("future")
            return None
        if event.event_id in self.events:
            previous = self.events[event.event_id][1]
            self._metric("duplicate" if previous == payload else "id_conflict")
            return None
        if len(self.events) >= self.capacity:
            self._metric("capacity_dropped")
            return None
        self.events[event.event_id] = (event, payload, now)
        self._metric("received")
        return event

    def report(self, category=1, ttl=900, radius=5000, event_id=None):
        """Build, sign and send a report from the location seam.

        D03: with no fresh fix the report is withheld (and counted), never sent
        with invented coordinates. Returns the sent ``RoadEvent`` or None.
        """
        if self._closed:
            return None
        fix = self.location.fix()
        if fix is None or not fix.fresh:
            self._metric("report_withheld_no_fix")
            return None
        try:
            event = RoadEvent(
                urandom(16) if event_id is None else event_id,
                category,
                fix.latitude_e5,
                fix.longitude_e5,
                fix.heading_cdeg,
                self.clock(),
                ttl,
                radius,
            )
        except ProtocolError:
            # Out-of-range fix: treat as no usable fix (D03) - withhold, never send.
            self._metric("report_withheld_invalid_fix")
            return None
        signed = sign_event(event, self.key)
        self.radio.send(encode_signed(signed))
        self._metric("sent")
        return event

    def alerts(self):
        """Stored (unexpired) events, oldest first.

        Use ``relevant_alerts()`` for presentation.
        """
        self.prune()
        return [entry[0] for entry in self.events.values()]

    def relevant_alerts(self):
        """Return known, unexpired events relevant to the current fresh fix."""
        events = self.alerts()
        fix = self.location.fix()
        if fix is None or not fix.fresh:
            return []
        lat, lon, heading = fix.latitude_e5, fix.longitude_e5, fix.heading_cdeg
        if (
            type(lat) is not int
            or not -9000000 <= lat <= 9000000
            or type(lon) is not int
            or not -18000000 <= lon <= 18000000
            or type(heading) is not int
            or not 0 <= heading < 36000
        ):
            return []
        lat, lon, heading = lat / 100000, lon / 100000, heading / 100
        p1 = math.radians(lat)
        result = []
        for event in events:
            if event.category not in (1, 2, 3):
                continue
            p2 = math.radians(event.latitude_e5 / 100000)
            dl = math.radians(event.longitude_e5 / 100000 - lon)
            dp = p2 - p1
            a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
            distance = 12742000 * math.asin(math.sqrt(min(1, max(0, a))))
            if distance > event.radius_m:
                continue
            if event.heading_cdeg is not None:
                if abs((heading - event.heading_cdeg / 100 + 180) % 360 - 180) > 60:
                    continue
            if distance > 25:
                east = math.sin(dl) * math.cos(p2)
                north = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
                bearing = math.degrees(math.atan2(east, north)) % 360
                if abs((heading - bearing + 180) % 360 - 180) > 90:
                    continue
            result.append(event)
        return result

    def run(self, max_steps=None, pace=None):
        """Poll loop. ``pace`` runs after each step (board low-power pacing);
        ``max_steps`` bounds the loop for tests. Returns the step count."""
        steps = 0
        while not self._closed:
            self.step()
            if pace is not None:
                pace()
            steps += 1
            if max_steps is not None and steps >= max_steps:
                break
        return steps

    def close(self):
        """Finalise the app: close the bearer and clear the store.

        After close the app is inert: ``step``/``ingest``/``report`` return
        None, ``run`` does nothing and ``alerts`` returns [], so a closed app
        can neither mutate state nor transmit.
        """
        if self._closed:
            return
        self._closed = True
        self.radio.close()
        self.events.clear()
