# Drive app core — on-device validation evidence

Recorded 2026-12-19 on **Wawet-7288** (`d40592537288`), `/dev/ttyACM0`, Heltec
WiFi LoRa 32 V4.3 (ESP32-S3), MicroPython driven by `mpremote`. These are the
raw device transcripts behind the figures quoted in `docs/validation.md`.
Neither run transmits on LoRa: the app-core harness uses a stub bearer and the
integration smoke is receive-only.

## App-core harness — `test_app_core.py`

Stub bearer, no RF. Re-run after the review hardening and the post-close
inertness contract. 12/12 pass, exit 0.

```text
PASS valid_frame_ingested
PASS received_counted
PASS tampered_rejected
PASS unauthenticated_counted
PASS expired_dropped
PASS future_dropped
PASS duplicate_counted
PASS report_withheld_without_fix
PASS withholding_counted
PASS report_with_fresh_fix_sent
PASS frame_on_wire
PASS sent_frame_verifies
SUMMARY total=12 passed=12 failed=0
DEVICE_TEST_EXIT 0
```

## Integration smoke — `integration_smoke.py` (bench, receive-only)

Wires `DriveApp` to the real `wawet_lora.SX1262Radio` bearer and polls 10 times;
confirms the app core runs against the real bearer without crashing. `metrics
{}` means no frames arrived (idle channel — live reception needs a transmitter);
the bearer send/receive path is proven separately by the 6/6 three-node exchange.

```text
BOARD_UID d40592537288
RADIO_UP
POLLED 10 metrics {}
INTEGRATION_SMOKE_OK
```

`test_app_core.py` is committed under `devices/drive/firmware/` and is
reproducible with `mpremote`; the integration smoke is a bench harness kept out
of the gated tree.