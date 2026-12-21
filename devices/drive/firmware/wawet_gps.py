"""Wawet Drive GPS/NMEA receive core - a dependency-free NMEA-0183 parser.

Pre-built for the card 06 bench spike: the maintainer ordered four Lobamop
L76K GNSS modules (Amazon UK, fitted to the bench boards 21 December 2026);
the L76K is the Candidate A class from ``docs/research/gnss-module-candidates.md``.
This module
is the receive half of that spike - it turns the module's NMEA stream into fix
readings. It is pure Python with no board imports, so it imports under CPython
(``tests/test_wawet_gps_host.py``) and runs unchanged on the board.

The L76K outputs NMEA-0183 at 9600 baud by default (Quectel hardware design,
Source 14 of the study; confirmed on hardware 21 December 2026). The V4.3's
SH1.25-8-pin GNSS interface wiring (boards confirmed ESP32-S3R2): the module
TX lands on GPIO39 (board RX) and the board TX net is GPIO38 - the datasheet's
GNSS_RX/GNSS_TX labels are module-pin perspective, and a spike that listened
on GPIO38 saw nothing. Bring-up per Heltec's WiFi_LoRa_32_V4_FactoryTest +
Meshtastic heltec_v4: VGNSS_Ctrl (GPIO34) low = power on, RST_GPS (GPIO42) low
pulse then high = run, WAKE_UP (GPIO40) high = force wake, ~2 s settle; GPIO41
is PPS.

Scope and limits:

* Parses GGA, RMC, ZDA, GSA, GSV and VTG from any talker id (GP/GN/GL/BD/QZ/
  ...). GSA/GSV/VTG feed diagnostic fields (fix type, satellites used/in
  view, C/N0, DOP, speed/course); they never gate ``fresh``. Other sentence
  types - including ``$GPTXT`` antenna-status messages such as "ANTENNA
  OPEN", which the L76K emits by design with its integrated passive patch
  antenna (Quectel: passive antennas are not detectable; VDD_RF carries no
  current) - are counted and skipped, inert with respect to the fix.
  Checksums are verified; corrupt sentences are dropped, never parsed.
* ``GpsFix.fresh`` is the D03 gate in NMEA terms: an active fix needs RMC
  status 'A', coordinates and a time, and must not be contradicted by a GGA
  the receiver already declared no-fix (quality 0). A malformed time or date
  field clears it rather than keeping a stale value. Without ``fresh`` a
  report must be withheld - the parser never invents a position or time.
* Every ``GpsFix`` field is meaningful only when ``fresh`` is True; a
  consumer must check ``fresh`` before trusting ``utc_time``/``epoch_seconds``
  etc. ``fresh`` reflects the latest sentence, not wall-clock recency: NMEA
  carries no sequence numbers, so a stream stop or replay is indistinguishable
  in-band, and a location-provider adapter must age fixes itself (compare
  ``epoch_seconds`` against its own clock). ``fresh`` can be True with
  ``epoch_seconds`` None (RMC 'A' without a parseable date).
* Two-digit years map to 2000-2099 (documented assumption: GNSS receivers in
  service post-2000 only emit 20xx dates). Day-of-month is validated
  (leap-aware), so e.g. Feb 31 is rejected, not rolled over.
* ``GpsFix`` duck-types ``wawet_app.Fix`` (``latitude_e5``/``longitude_e5``/
  ``heading_cdeg``/``fresh``), so a future location-provider adapter can hand
  fixes straight to the app core. Integration is deliberately NOT wired yet:
  it lands after the module is physically validated (cold/warm starts,
  time-validity, poor-sky behaviour - the card 06 evidence).
* Bounded by construction: line buffer capped (``max_line``), recent-sentence
  debug list capped, low-cardinality integer stats. Never raises on garbage.
  bytes.decode/str.encode rely on MicroPython's CPython-compat layer; the
  target build (v1.29.0 / ESP32-S3) is proven to have it (on-device 20/20),
  but a build without it would mark every sentence malformed.
"""

MAX_LINE_DEFAULT = 128  # NMEA-0183 caps a sentence at 82 chars; 128 is headroom
MAX_RECENT = 8  # debug window of recent raw sentences


def _days_from_civil(year, month, day):
    """Days since 1970-01-01 for a proleptic Gregorian date (Hinnant's
    algorithm, pure integer arithmetic - no datetime dependency)."""
    if month <= 2:
        year -= 1
    era = year // 400 if year >= 0 else (year - 399) // 400
    year_of_era = year - era * 400
    day_of_year = (153 * (month + (-3 if month > 2 else 9)) + 2) // 5 + day - 1
    day_of_era = year_of_era * 365 + year_of_era // 4 - year_of_era // 100 + day_of_year
    return era * 146097 + day_of_era - 719468


class GpsFix:
    """One merged GNSS reading: position, time and the D03 freshness gate.

    Duck-types ``wawet_app.Fix``; the extra fields (quality, satellites, hdop,
    utc_time/utc_date/epoch_seconds) are what the card 06 evidence needs.
    ``fresh`` is computed, never stored: it is True only when the stream says
    the fix is active, positioned and timed.
    """

    __slots__ = (
        "latitude_e5",
        "longitude_e5",
        "heading_cdeg",
        "quality",
        "satellites",
        "hdop",
        "utc_time",
        "utc_date",
        "epoch_seconds",
        "fix_type",
        "sv_used",
        "sv_in_view",
        "cn0_max",
        "cn0_avg",
        "pdop",
        "vdop",
        "speed_knots",
        "course_true",
        "_gga_seen",
        "_status",
    )

    def __init__(self):
        self.latitude_e5 = None
        self.longitude_e5 = None
        self.heading_cdeg = None
        self.quality = 0
        self.satellites = 0
        self.hdop = None
        self.utc_time = None
        self.utc_date = None
        self.epoch_seconds = None
        # GSA/GSV/VTG diagnostics - never inputs to the ``fresh`` gate.
        self.fix_type = None  # GSA: 1=no fix, 2=2D, 3=3D
        self.sv_used = 0  # GSA: satellites used in the solution
        self.sv_in_view = 0  # GSV: satellites tracked, all constellations
        self.cn0_max = None  # GSV: strongest C/N0 seen (dB-Hz)
        self.cn0_avg = None  # GSV: mean C/N0 over locked satellites
        self.pdop = None
        self.vdop = None
        self.speed_knots = None  # VTG
        self.course_true = None  # VTG
        self._gga_seen = False
        self._status = None

    @property
    def fresh(self):
        """D03 gate: RMC active status, coordinates, a time, and no GGA no-fix.

        RMC 'A' is the receiver's fix-valid declaration, so an RMC-only stream
        (no GGA ever seen) can be fresh on status alone. But once a GGA has
        been seen, a receiver-declared no-fix (quality 0) contradicts any 'A'
        and fails the gate. Satellites/hdop stay bench evidence, not inputs.
        """
        return (
            self._status == "A"
            and self.latitude_e5 is not None
            and self.longitude_e5 is not None
            and self.utc_time is not None
            and (not self._gga_seen or self.quality >= 1)
        )

    def describe(self):
        """One-line human-readable status for bench logs.

        Always appends the GSA/GSV/VTG diagnostics (fix type, satellites
        used/in view, C/N0) so an acquisition run that has not fixed yet is
        still informative.
        """
        diag = "fix_type=%s sv_used=%d sv_in_view=%d cn0max=%s" % (
            self.fix_type,
            self.sv_used,
            self.sv_in_view,
            self.cn0_max,
        )
        if not self.fresh:
            return "no fresh fix (status=%s quality=%d sats=%d) %s" % (
                self._status,
                self.quality,
                self.satellites,
                diag,
            )
        return "FIX lat=%s lon=%s t=%s date=%s epoch=%s q=%d sats=%d hdop=%s %s" % (
            self.latitude_e5,
            self.longitude_e5,
            self.utc_time,
            self.utc_date,
            self.epoch_seconds,
            self.quality,
            self.satellites,
            self.hdop,
            diag,
        )


def _to_int(value):
    """int or None; never raises."""
    if not value:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _to_float(value):
    """float or None; never raises."""
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _to_e5(value, hemi, max_deg):
    """NMEA ddmm.mmmm (+ hemisphere) -> degrees * 1e5 as int, or None.

    Out-of-range, non-finite or malformed coordinates yield None (no fix),
    never a guess. A decimal point is required (NMEA always carries one), and
    the final decimal is bounded by max_deg so 90 deg 30 min cannot slip
    through as a valid latitude. Rounding is nearest; ties may differ by 1
    unit between CPython and MicroPython (irrelevant at 1e-5 degrees).
    """
    if not value or len(value) < 4 or "." not in value:
        return None
    if hemi not in ("N", "S", "E", "W", "n", "s", "e", "w"):
        return None
    raw = _to_float(value)
    if raw is None:
        return None
    if raw != raw or raw == float("inf") or raw == float("-inf"):
        return None  # nan/inf: never a position; int() would raise
    degrees = int(raw / 100)
    minutes = raw - degrees * 100
    if degrees > max_deg or minutes >= 60 or minutes < 0:
        return None
    decimal = degrees + minutes / 60.0
    if decimal > max_deg:
        return None  # e.g. 90 deg 30 min is impossible
    if hemi in ("S", "s", "W", "w"):
        decimal = -decimal
    return int(round(decimal * 100000.0))


def _parse_hhmmss(value):
    """'hhmmss[.sss]' -> (hh, mm, ss) ints, or None if malformed."""
    if not value or len(value) < 6:
        return None
    head = value[:6]
    for ch in head:
        if not ("0" <= ch <= "9"):
            return None
    hh = int(head[0:2])
    mm = int(head[2:4])
    ss = int(head[4:6])
    if hh > 23 or mm > 59 or ss > 59:
        return None
    return (hh, mm, ss)


_DAYS_IN_MONTH = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def _valid_ymd(year, month, day):
    """True if (year, month, day) is a real calendar date in 2000-2099.

    Leap-aware day-per-month check so e.g. Feb 31 is rejected rather than
    silently rolling over to March.
    """
    if not (2000 <= year <= 2099 and 1 <= month <= 12 and 1 <= day <= 31):
        return False
    max_day = _DAYS_IN_MONTH[month - 1]
    if month == 2 and year % 4 == 0 and (year % 100 != 0 or year % 400 == 0):
        max_day = 29
    return day <= max_day


def _parse_ddmmyy(value):
    """'ddmmyy' -> (year, month, day) with yy mapped to 2000-2099, or None."""
    if not value or len(value) != 6:
        return None
    for ch in value:
        if not ("0" <= ch <= "9"):
            return None
    day = int(value[0:2])
    month = int(value[2:4])
    year = 2000 + int(value[4:6])
    if _valid_ymd(year, month, day):
        return (year, month, day)
    return None


class NmeaParser:
    """Streaming NMEA-0183 parser: ``feed`` bytes, read ``fix``.

    Feed any chunk boundary; partial sentences are buffered (capped at
    ``max_line``). Checksum-failed, malformed and field-level errors are
    counted in ``stats`` and never raise. ``recent`` keeps the last few raw
    sentences (pre-checksum) for bench debugging.
    """

    def __init__(self, max_line=MAX_LINE_DEFAULT):
        if max_line < 8:
            raise ValueError("max_line must be at least 8")
        self.max_line = max_line
        self.fix = GpsFix()
        self.stats = {
            "seen": 0,
            "checksum_error": 0,
            "malformed": 0,
            "parse_error": 0,
            "line_overflow": 0,
            "gga": 0,
            "rmc": 0,
            "zda": 0,
            "gsa": 0,
            "gsv": 0,
            "vtg": 0,
            "other": 0,
        }
        self.recent = []
        self._buf = bytearray()
        self._time = None  # 'hhmmss[.sss]'
        self._date = None  # (year, month, day)
        self._status = None  # RMC 'A'/'V'
        self._gga_seen = False  # a GGA parsed; quality then gates freshness
        self._lat = None
        self._lon = None
        self._quality = 0
        self._satellites = 0
        self._hdop = None
        self._heading = None
        # GSA/GSV/VTG diagnostics (never gate ``fresh``).
        self._fix_type = None
        self._sv_used = 0
        self._sv_inview = {}  # talker id -> in-view count (GSV field 3)
        self._cn0_max = None
        self._cn0_sum = 0
        self._cn0_n = 0
        self._pdop = None
        self._vdop = None
        self._speed_knots = None
        self._course_true = None

    def _metric(self, name):
        self.stats[name] = self.stats.get(name, 0) + 1

    def feed(self, data):
        """Consume bytes/bytearray/str; returns the latest ``fix``."""
        if isinstance(data, str):
            data = data.encode()
        for byte in data:
            if byte == 0x0A:  # LF ends a sentence
                if self._buf:
                    self._sentence(bytes(self._buf))
                self._buf = bytearray()
            elif byte == 0x0D:  # CR ignored
                continue
            elif byte == 0x24:  # '$' starts (or restarts) a sentence
                self._buf = bytearray((0x24,))
            elif len(self._buf) >= self.max_line:
                self._metric("line_overflow")
                self._buf = bytearray()
            else:
                self._buf.append(byte)
        return self.fix

    def _sentence(self, raw):
        self._metric("seen")
        if len(self.recent) >= MAX_RECENT:
            del self.recent[0]
        try:
            self.recent.append(raw.decode("ascii", "replace"))
            text = raw.decode("ascii")
        except Exception:
            # MicroPython has no UnicodeDecodeError; bytes.decode only fails
            # on invalid input, so a broad catch is precisely scoped here.
            self._metric("malformed")
            return
        text = text.strip()
        if not text.startswith("$"):
            self._metric("malformed")
            return
        body, star, checksum = text[1:].partition("*")
        if not star:
            self._metric("malformed")
            return
        if len(checksum) != 2:
            self._metric("malformed")
            return
        computed = 0
        for ch in body.encode("ascii"):
            computed ^= ch
        try:
            stated = int(checksum, 16)
        except ValueError:
            self._metric("checksum_error")
            return
        if computed != stated:
            self._metric("checksum_error")
            return
        # Sentence type: 3 chars after a 2-char talker (NMEA standard: comma
        # at body[5]), or 3 chars alone for talker-less receivers (comma at
        # body[3]). body[3] == ',' unambiguously marks the talker-less form.
        if len(body) < 5:
            self._metric("malformed")
            return
        if body[3] == ",":
            talker = ""
            kind = body[0:3]
            rest = body[4:] if len(body) > 4 else ""
        elif len(body) >= 6 and body[5] == ",":
            talker = body[0:2]
            kind = body[2:5]
            rest = body[6:]
        else:
            self._metric("malformed")
            return
        fields = rest.split(",") if rest else []
        if kind == "GGA":
            self._gga(fields)
        elif kind == "RMC":
            self._rmc(fields)
        elif kind == "ZDA":
            self._zda(fields)
        elif kind == "GSA":
            self._gsa(fields)
        elif kind == "GSV":
            self._gsv(talker, fields)
        elif kind == "VTG":
            self._vtg(fields)
        else:
            self._metric("other")

    def _rebuild(self):
        self.fix.latitude_e5 = self._lat
        self.fix.longitude_e5 = self._lon
        self.fix.heading_cdeg = self._heading
        self.fix.quality = self._quality
        self.fix.satellites = self._satellites
        self.fix.hdop = self._hdop
        self.fix.utc_time = self._time
        self.fix.utc_date = (
            "%02d%02d%02d" % (self._date[0] % 100, self._date[1], self._date[2])
            if self._date
            else None
        )
        seconds = self._time_hhmmss_seconds()
        if self._date and seconds is not None:
            self.fix.epoch_seconds = (
                _days_from_civil(self._date[0], self._date[1], self._date[2]) * 86400 + seconds
            )
        else:
            self.fix.epoch_seconds = None
        self.fix._gga_seen = self._gga_seen
        self.fix._status = self._status
        # GSA/GSV/VTG diagnostics (independent of the freshness gate).
        self.fix.fix_type = self._fix_type
        self.fix.sv_used = self._sv_used
        self.fix.sv_in_view = sum(self._sv_inview.values())
        self.fix.cn0_max = self._cn0_max
        self.fix.cn0_avg = (self._cn0_sum / self._cn0_n) if self._cn0_n else None
        self.fix.pdop = self._pdop
        self.fix.vdop = self._vdop
        self.fix.speed_knots = self._speed_knots
        self.fix.course_true = self._course_true

    def _time_hhmmss_seconds(self):
        parts = _parse_hhmmss(self._time)
        if parts is None:
            return None
        return parts[0] * 3600 + parts[1] * 60 + parts[2]

    def _set_time(self, value):
        """Store a valid HHMMSS time; malformed/empty clears it (D03 fail-closed).

        A corrupted time field must never leave a stale time behind that a
        consumer could read as current.
        """
        if _parse_hhmmss(value) is not None:
            self._time = value
        else:
            self._time = None
            self._metric("parse_error")

    def _gga(self, fields):
        self._metric("gga")
        if len(fields) < 6:
            self._metric("parse_error")
            return
        self._gga_seen = True
        self._set_time(fields[0])
        self._lat = _to_e5(fields[1], fields[2] if len(fields) > 2 else "", 90)
        self._lon = _to_e5(fields[3], fields[4] if len(fields) > 4 else "", 180)
        quality = _to_int(fields[5])
        self._quality = quality if quality is not None else 0
        if len(fields) > 6:
            satellites = _to_int(fields[6])
            self._satellites = satellites if satellites is not None else self._satellites
        if len(fields) > 7:
            hdop = _to_float(fields[7])
            if hdop is not None:
                self._hdop = hdop
        self._rebuild()

    def _rmc(self, fields):
        self._metric("rmc")
        if len(fields) < 3:
            self._metric("parse_error")
            return
        self._set_time(fields[0])
        self._status = fields[1] if len(fields) > 1 else None
        self._lat = _to_e5(fields[2], fields[3] if len(fields) > 3 else "", 90)
        self._lon = _to_e5(fields[4], fields[5] if len(fields) > 5 else "", 180)
        if len(fields) > 7 and fields[7]:
            course = _to_float(fields[7])
            if course is not None and 0.0 <= course < 360.0:
                self._heading = int(round(course * 100)) % 36000
        if len(fields) > 8 and fields[8]:
            parsed = _parse_ddmmyy(fields[8])
            if parsed is not None:
                self._date = parsed
            else:
                self._date = None  # malformed: fail closed, never keep a stale date
                self._metric("parse_error")
        self._rebuild()

    def _zda(self, fields):
        self._metric("zda")
        if len(fields) < 4:
            self._metric("parse_error")
            return
        self._set_time(fields[0])
        day = _to_int(fields[1])
        month = _to_int(fields[2])
        year = _to_int(fields[3])
        if (
            year is not None
            and month is not None
            and day is not None
            and _valid_ymd(year, month, day)
        ):
            self._date = (year, month, day)
        else:
            self._metric("parse_error")
        self._rebuild()

    def _gsa(self, fields):
        """GSA: fix mode/type, satellites used, PDOP/VDOP. Diagnostics only."""
        self._metric("gsa")
        if len(fields) < 2:
            self._metric("parse_error")
            return
        fix_type = _to_int(fields[1])
        if fix_type in (1, 2, 3):
            self._fix_type = fix_type
        used = 0
        for prn in fields[2:14]:
            if prn:
                used += 1
        if used:
            self._sv_used = used
        if len(fields) > 14:
            pdop = _to_float(fields[14])
            if pdop is not None:
                self._pdop = pdop
        if len(fields) > 16:
            vdop = _to_float(fields[16])
            if vdop is not None:
                self._vdop = vdop
        self._rebuild()

    def _gsv(self, talker, fields):
        """GSV: satellites in view per constellation + C/N0 per satellite.

        Field 3 is the in-view count for this constellation (repeated across
        the multi-part sentences), keyed by talker so the total is the sum of
        the latest count per constellation. Each 4-field SV entry carries
        (prn, elevation, azimuth, C/N0); C/N0 drives the max/mean diagnostics.
        Diagnostics only - never gates ``fresh``.
        """
        self._metric("gsv")
        if len(fields) < 3:
            self._metric("parse_error")
            return
        num_sv = _to_int(fields[2])
        if num_sv is not None and num_sv >= 0:
            self._sv_inview[talker] = num_sv
        index = 3
        count = len(fields)
        while index + 3 < count:
            cn0 = _to_int(fields[index + 3])
            if cn0 is not None:
                if self._cn0_max is None or cn0 > self._cn0_max:
                    self._cn0_max = cn0
                if cn0 > 0:
                    self._cn0_sum += cn0
                    self._cn0_n += 1
            index += 4
        self._rebuild()

    def _vtg(self, fields):
        """VTG: course over ground (true) and speed (knots). Diagnostics only."""
        self._metric("vtg")
        if len(fields) < 5:
            self._metric("parse_error")
        else:
            course = _to_float(fields[0])
            if course is not None and 0.0 <= course < 360.0:
                self._course_true = course
            speed = _to_float(fields[4])
            if speed is not None and speed >= 0.0:
                self._speed_knots = speed
        self._rebuild()
