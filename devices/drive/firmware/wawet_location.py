"""Wawet Drive location hybrid - best-of-both onboard GNSS + phone location.

ADR 0012 (direction re-confirmed and clarified 22 December 2026): the Drive uses
BOTH its onboard GNSS receiver AND a paired phone's location, adopting whichever
has the best available fix. Indoors, or where the vehicle blocks the sky view,
the onboard GNSS has no fix and the phone's location (WiFi/cell-derived, coarser
than a GNSS fix) keeps located reporting and development alive; in open-sky
vehicle use the onboard GNSS gives the precise fix. Where neither source has a
fresh fix a report is withheld (requirement D03) - this module never invents a
position or time.

This module is pure Python with no board imports, so it is host-testable under
CPython (``tests/test_wawet_location_host.py``) and runs unchanged on the board.
It sits behind the same agnostic ``LocationProvider`` seam (a ``fix()`` method)
as ``wawet_app.NoLocation``: pass a ``LocationSelector`` as the app's ``location``
and ``DriveApp`` works unchanged - the app core needs no edit for the hybrid.

Selection policy (documented, tunable):

* Every provider ages its fix against the injected clock; a stale fix is dropped
  (D03: never report from stale data). The onboard-GNSS provider additionally
  honours the parser's own ``fresh`` gate (RMC 'A' + coordinates + time, not
  contradicted by a receiver-declared no-fix).
* Among fresh fixes the selector takes the FIRST provider in preference order
  that yields one. Onboard GNSS is listed first because a fresh GNSS fix is the
  more accurate standalone source, so the effective rule is: GNSS when it has a
  usable fix, phone when it does not, withheld when neither does. That is the
  best-of-both direction in practice - the phone wins exactly the cases the
  maintainer called out (indoor development, vehicle blocking the sky view).
* Refinement path: if field evidence ever shows the onboard fix is sometimes
  worse than the phone's, an accuracy-based comparison can be added here without
  touching the app core (the seam is agnostic). It is deliberately not built yet:
  comparing a GNSS C/N0 against a phone accuracy radius needs a common metric we
  have no measured basis for, and inventing one would violate the no-fabricated-
  measurements rule.

Board integration note: the GNSS provider only ages and gates the parser's fix;
feeding NMEA bytes into the parser (UART on GPIO39) stays a board-integration
concern, and wiring the selector into the running board app lands after the
module's physical validation (card 06 evidence: cold/warm TTFF, poor-sky
behaviour). The phone provider's ``update`` is the seam the BLE op 0x03
("supply fresh location/time") ingest path will call once that op is wired.
"""

from wawet_app import Fix


class GnssLocationProvider:
    """Ages the onboard GNSS parser's fix against the clock (D03).

    ``parser`` is any object exposing ``.fix`` (a ``wawet_gps.GpsFix`` or a duck
    type with ``fresh``/``epoch_seconds``/coordinates). ``clock`` is a callable
    returning the current Unix time in seconds; for ageing to be meaningful the
    board must supply a clock in the same epoch as GNSS time (set from the
    receiver's ZDA/RMC once available, or NTP). ``max_age_seconds`` bounds how
    old a fix may be and still be used - when the NMEA stream stops, ``epoch_
    seconds`` stops advancing, the age grows past the bound, and the provider
    starts withholding instead of serving a stale position.
    """

    def __init__(self, parser, clock, max_age_seconds=30):
        if max_age_seconds < 0:
            raise ValueError("max_age_seconds must be non-negative")
        self.parser = parser
        self.clock = clock
        self.max_age_seconds = max_age_seconds

    def fix(self):
        fix = self.parser.fix
        if fix is None or not fix.fresh:
            return None
        epoch = getattr(fix, "epoch_seconds", None)
        if epoch is not None and self.clock() - epoch > self.max_age_seconds:
            return None  # stale: D03 withholding, never a stale report
        return fix


class PhoneLocationProvider:
    """Holds the most recent phone-supplied location, aged against the clock.

    ``update`` is called by the BLE control path (op 0x03) when a paired phone
    supplies a fresh fix. The provider ages it against the injected clock so a
    phone that goes away, locks, or stops supplying withholds rather than serving
    a stale position (D03). It stores coordinates only; authenticity/ownership of
    the phone is the pairing layer's concern (``wawet_pairing``), not this seam's.
    """

    def __init__(self, clock, max_age_seconds=30):
        if max_age_seconds < 0:
            raise ValueError("max_age_seconds must be non-negative")
        self.clock = clock
        self.max_age_seconds = max_age_seconds
        self._fix = None
        self._received_at = None

    def update(self, latitude_e5, longitude_e5, heading_cdeg=None):
        """Record a fresh phone fix (called from the op 0x03 ingest path)."""
        self._fix = Fix(latitude_e5, longitude_e5, heading_cdeg, fresh=True)
        self._received_at = self.clock()

    def fix(self):
        if self._fix is None or self._received_at is None:
            return None
        if self.clock() - self._received_at > self.max_age_seconds:
            return None  # phone went stale: withhold, never serve a stale fix
        return self._fix


class LocationSelector:
    """Best-of-both seam: the first fresh fix in preference order wins (ADR 0012).

    ``providers`` is ordered most-preferred first (e.g. ``[gnss, phone]``). It
    returns the first fresh fix, or None when no provider has one - the app core
    then withholds the report (D03) rather than inventing a location. Providers
    are polled in order and the first fresh fix short-circuits, so a cheap/
    preferred source is consulted first.
    """

    def __init__(self, providers):
        self.providers = list(providers)

    def fix(self):
        for provider in self.providers:
            fix = provider.fix()
            if fix is not None and fix.fresh:
                return fix
        return None
