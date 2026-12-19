"""Dull custom LoRa transport: a broadcast byte link that replaces Reticulum.

For the MVP the Drive nodes only need to move authenticated event frames
between each other over a shared LoRa channel. Reticulum/RNS brings
addressing, routing, linking, announce and resource services that the MVP
does not use, so this module replaces it with the simplest thing that works:
a broadcast link with no addressing, no routing and no connection setup,
carrying opaque bytes.

Authenticity and key pinning stay in the authenticated v1/v2 envelope, and
replay/flood protection in the host-ingest guards (``wawet.security``); this
module never interprets the payload beyond a size bound. The radio is
injected as a ``RadioLink``, so the same transport drives a real SX1262 on the
Drive boards or the in-memory ``SimulatedRadioLink`` used by the tests and the
desktop simulator. The bench radio profile (868.3 MHz, SF8/BW125, 5 dBm cap)
lives in the radio driver, not here.
"""

import time
from collections.abc import Callable
from typing import Protocol

from wawet.transport import Delivery, Receiver

MEDIUM = "lora"


def _wall_clock() -> int:
    return int(time.time())


class RadioLink(Protocol):
    """Minimal byte-radio seam: a receive handler, a send, and a close."""

    def set_receive_handler(self, handler: Callable[[bytes], None]) -> None: ...
    def send(self, payload: bytes) -> None: ...
    def close(self) -> None: ...


class BroadcastNetwork:
    """A shared simulated LoRa channel: every attached radio hears every send.

    This is LoRa shared-medium behaviour at MVP scale -- broadcast, no
    addressing, best-effort -- which is all the Drive mesh needs. A sender
    never hears itself, matching a real half-duplex radio.
    """

    def __init__(self) -> None:
        self._links: list[SimulatedRadioLink] = []

    def attach(self, link: "SimulatedRadioLink") -> None:
        self._links.append(link)

    def _broadcast(self, sender: "SimulatedRadioLink", payload: bytes) -> None:
        for link in list(self._links):
            if link is not sender:
                link._receive(payload)


class SimulatedRadioLink:
    """In-memory ``RadioLink`` that broadcasts into a ``BroadcastNetwork``.

    Constructed against a network, which it attaches to on creation. Sends are
    delivered to every other link on the same network; there is no addressing
    and no delivery guarantee, exactly like the real channel at this scale.
    """

    def __init__(self, network: BroadcastNetwork | None = None) -> None:
        self._network = network if network is not None else BroadcastNetwork()
        self._handler: Callable[[bytes], None] | None = None
        self._closed = False
        self._network.attach(self)

    def set_receive_handler(self, handler: Callable[[bytes], None]) -> None:
        self._handler = handler

    def send(self, payload: bytes) -> None:
        if self._closed:
            raise RuntimeError("radio link is closed")
        if type(payload) is not bytes:
            raise TypeError("payload must be bytes")
        self._network._broadcast(self, payload)

    def _receive(self, payload: bytes) -> None:
        if not self._closed and self._handler is not None:
            self._handler(payload)

    def close(self) -> None:
        self._closed = True
        self._handler = None


class CustomLoraTransport:
    """``EventTransport`` over an injected ``RadioLink``, with no Reticulum.

    ``subscribe`` installs one receiver and points the link's receive handler
    at it; every inbound frame is handed to the receiver with a conservative
    ``Delivery(medium="lora", authenticated=False)`` -- the transport never
    claims authentication, the envelope proves it. ``send`` enforces a payload
    bound and hands the bytes to the link. ``close`` is idempotent. Counters
    are exposed by ``stats()`` as low-cardinality integers.
    """

    def __init__(
        self,
        link: RadioLink,
        *,
        clock: Callable[[], int] | None = None,
        max_payload: int = 255,  # SX1262 bearer MTU; fail early, not at the radio
    ) -> None:
        if type(max_payload) is not int or max_payload < 1:
            raise ValueError("max_payload must be a positive integer")
        self._link = link
        self._clock = clock if clock is not None else _wall_clock
        self._max_payload = max_payload
        self._receiver: Receiver | None = None
        self._closed = False
        self._stats: dict[str, int] = {
            "sent": 0,
            "received": 0,
            "receiver_errors": 0,
        }

    def subscribe(self, receiver: Receiver) -> None:
        if self._closed:
            raise RuntimeError("transport is closed")
        self._receiver = receiver
        self._link.set_receive_handler(self._on_link_bytes)

    def send(self, payload: bytes) -> None:
        if self._closed:
            raise RuntimeError("transport is closed")
        if type(payload) is not bytes or len(payload) > self._max_payload:
            raise ValueError(f"transport requires at most {self._max_payload} bytes")
        self._link.send(payload)
        self._stats["sent"] += 1

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._receiver = None
        self._link.close()

    def stats(self) -> dict[str, int]:
        return dict(self._stats)

    def _on_link_bytes(self, data: bytes) -> None:
        receiver = self._receiver
        if receiver is None or self._closed:
            return
        try:
            receiver(bytes(data), Delivery(self._clock(), MEDIUM))
        except Exception:
            self._stats["receiver_errors"] += 1
        else:
            self._stats["received"] += 1
