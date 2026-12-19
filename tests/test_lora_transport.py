"""Tests for the dull custom LoRa transport (no Reticulum anywhere)."""

import ast
import inspect
import unittest

from wawet import lora_transport
from wawet.lora_transport import (
    BroadcastNetwork,
    CustomLoraTransport,
    SimulatedRadioLink,
)
from wawet.protocol import RoadEvent, decode, encode
from wawet.transport import Delivery


def _event() -> RoadEvent:
    return RoadEvent(
        event_id=(1).to_bytes(16, "big"),
        category=1,
        latitude_e5=5150000,
        longitude_e5=-100000,
        heading_cdeg=None,
        created_at=1000,
    )


class ThreeNodeBroadcastTest(unittest.TestCase):
    def setUp(self) -> None:
        self.network = BroadcastNetwork()
        self.links = [SimulatedRadioLink(self.network) for _ in range(3)]
        self.transports = [CustomLoraTransport(link) for link in self.links]
        self.received: list[list[tuple[bytes, Delivery]]] = [[] for _ in range(3)]
        for i, transport in enumerate(self.transports):
            transport.subscribe(
                lambda payload, delivery, idx=i: self.received[idx].append((payload, delivery))
            )

    def test_broadcast_reaches_other_nodes_not_sender(self) -> None:
        frame = encode(_event())
        self.transports[0].send(frame)
        self.assertEqual(self.received[0], [])
        self.assertEqual(len(self.received[1]), 1)
        self.assertEqual(len(self.received[2]), 1)
        self.assertEqual(self.received[1][0][0], frame)
        self.assertEqual(self.received[2][0][0], frame)

    def test_v1_frame_round_trips_byte_identical(self) -> None:
        event = _event()
        frame = encode(event)
        self.transports[0].send(frame)
        received = self.received[1][0][0]
        self.assertEqual(received, frame)
        self.assertEqual(decode(received), event)

    def test_delivery_is_conservative(self) -> None:
        self.transports[0].send(encode(_event()))
        _payload, delivery = self.received[1][0]
        self.assertEqual(delivery.medium, "lora")
        self.assertFalse(delivery.authenticated)


class TransportBehaviourTest(unittest.TestCase):
    def test_send_after_close_raises(self) -> None:
        transport = CustomLoraTransport(SimulatedRadioLink(BroadcastNetwork()))
        transport.close()
        with self.assertRaises(RuntimeError):
            transport.send(b"x")

    def test_oversize_payload_raises(self) -> None:
        transport = CustomLoraTransport(SimulatedRadioLink(BroadcastNetwork()), max_payload=4)
        with self.assertRaises(ValueError):
            transport.send(b"12345")

    def test_receiver_error_counted_not_propagated(self) -> None:
        network = BroadcastNetwork()
        transport = CustomLoraTransport(SimulatedRadioLink(network))

        def boom(payload: bytes, delivery: object) -> None:
            raise RuntimeError("boom")

        transport.subscribe(boom)
        SimulatedRadioLink(network).send(b"data")
        self.assertEqual(transport.stats()["receiver_errors"], 1)
        self.assertEqual(transport.stats()["received"], 0)

    def test_close_is_idempotent(self) -> None:
        transport = CustomLoraTransport(SimulatedRadioLink(BroadcastNetwork()))
        transport.close()
        transport.close()

    def test_stats_counts_sent_and_received(self) -> None:
        network = BroadcastNetwork()
        transport = CustomLoraTransport(SimulatedRadioLink(network))
        transport.subscribe(lambda payload, delivery: None)
        CustomLoraTransport(SimulatedRadioLink(network)).send(b"hello")
        self.assertEqual(transport.stats()["received"], 1)
        transport.send(b"world")
        self.assertEqual(transport.stats()["sent"], 1)


class NoReticulumTest(unittest.TestCase):
    def test_module_imports_neither_rns_nor_reticulum(self) -> None:
        tree = ast.parse(inspect.getsource(lora_transport))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for name in names:
                lowered = name.lower()
                self.assertNotIn("rns", lowered)
                self.assertNotIn("reticulum", lowered)


if __name__ == "__main__":
    unittest.main()
