"""MicroPython port of the v1 road-event envelope.

Bit-exact with packages/wawet/protocol.py (CPython reference): same 38-byte
frame (">2sB16sBiiHIHH"), same magic/version, same validation. RoadEvent is a
plain class because MicroPython has no dataclasses. Validated on-device against
the CPython reference vectors embedded in test_device_auth.py.
"""

import struct

MAGIC = b"\xa7\xe1"
VERSION = 1
FRAME_FMT = ">2sB16sBiiHIHH"
FRAME_SIZE = struct.calcsize(FRAME_FMT)  # 38
MAX_TTL = 3600
MAX_RADIUS = 10000
UNKNOWN_HEADING = 65535


class ProtocolError(ValueError):
    """A frame or domain field does not conform to version 1."""


def _integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ProtocolError("%s must be an integer in [%d, %d]" % (name, low, high))


class RoadEvent:
    """A v1 road event (plain class; MicroPython has no dataclasses)."""

    __slots__ = (
        "event_id",
        "category",
        "latitude_e5",
        "longitude_e5",
        "heading_cdeg",
        "created_at",
        "ttl_seconds",
        "radius_m",
    )

    def __init__(
        self,
        event_id,
        category,
        latitude_e5,
        longitude_e5,
        heading_cdeg,
        created_at,
        ttl_seconds=900,
        radius_m=5000,
    ):
        if type(event_id) is not bytes or len(event_id) != 16 or not any(event_id):
            raise ProtocolError("event ID must be 16 nonzero-in-aggregate bytes")
        _integer(category, 1, 255, "category")
        _integer(latitude_e5, -9000000, 9000000, "latitude_e5")
        _integer(longitude_e5, -18000000, 18000000, "longitude_e5")
        if heading_cdeg is not None:
            _integer(heading_cdeg, 0, 35999, "heading_cdeg")
        _integer(created_at, 0, 0xFFFFFFFF, "created_at")
        _integer(ttl_seconds, 1, MAX_TTL, "ttl_seconds")
        _integer(radius_m, 1, MAX_RADIUS, "radius_m")
        self.event_id = event_id
        self.category = category
        self.latitude_e5 = latitude_e5
        self.longitude_e5 = longitude_e5
        self.heading_cdeg = heading_cdeg
        self.created_at = created_at
        self.ttl_seconds = ttl_seconds
        self.radius_m = radius_m

    @property
    def expires_at(self):
        return self.created_at + self.ttl_seconds

    def expired(self, now):
        return now >= self.expires_at


def encode(event):
    return struct.pack(
        FRAME_FMT,
        MAGIC,
        VERSION,
        event.event_id,
        event.category,
        event.latitude_e5,
        event.longitude_e5,
        UNKNOWN_HEADING if event.heading_cdeg is None else event.heading_cdeg,
        event.created_at,
        event.ttl_seconds,
        event.radius_m,
    )


def decode(payload):
    if type(payload) is not bytes or len(payload) != FRAME_SIZE:
        raise ProtocolError("expected exactly %d bytes" % FRAME_SIZE)
    (magic, version, identifier, category, lat, lon, heading, created, ttl, radius) = struct.unpack(
        FRAME_FMT, payload
    )
    if magic != MAGIC:
        raise ProtocolError("invalid magic")
    if version != VERSION:
        raise ProtocolError("unsupported version")
    return RoadEvent(
        identifier,
        category,
        lat,
        lon,
        None if heading == UNKNOWN_HEADING else heading,
        created,
        ttl,
        radius,
    )
