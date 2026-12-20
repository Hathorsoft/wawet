"""Bench integration smoke: the Drive app core over the real SX1262 bearer.

Receive-only - this never transmits on LoRa. It wires wawet_app.DriveApp to
the actual wawet_lora.SX1262Radio on a Heltec and polls a few times,
confirming the app core runs against the real bearer without crashing (the
A04 integration goal). Live frame reception is not exercised here (that needs
a transmitter); the bearer's send/receive path is proven separately by the
three-node exchange. Run via mpremote on an authorised bench board.
"""

import time

import machine
from wawet_app import DriveApp
from wawet_lora import BENCH_CFG, SX1262Radio
from wawet_sec import KeyPair, KeyRegistry


def main():
    print("BOARD_UID", machine.unique_id().hex())

    # Public deterministic fixture, built locally. Not real key material.
    key = KeyPair(bytes(range(16)), bytes(range(32)))
    reg = KeyRegistry()
    reg.pin(key.key_id, key.secret)

    def clock():
        # Provisional: the board RTC may be unset; fine for a receive-only
        # crash check. Card 06 settles the real time source.
        return time.time()

    bearer = SX1262Radio(BENCH_CFG)
    app = DriveApp(bearer, reg, key, clock)
    print("RADIO_UP")

    steps = 0
    for _ in range(10):
        app.step()  # poll (receive-only)
        steps += 1
        time.sleep_ms(100)

    print("POLLED", steps, "metrics", app.metrics)
    app.close()
    print("INTEGRATION_SMOKE_OK")


main()
