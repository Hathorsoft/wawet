# Architecture decisions

Record context, evidence, decision, alternatives, consequences and revisit gate.
Statuses: Proposed, Accepted, Experimental, Superseded. “Accepted” applies only
to the documented scope, not proof of a future product. Use [the template](template.md).

| ADR | Status |
| --- | --- |
| [0001 monorepo](0001-monorepo.md) | Accepted |
| [0002 networking](0002-reticulum.md) | Experimental |
| [0003 boundary](0003-transport-boundary.md) | Accepted |
| [0004 encoding](0004-encoding.md) | Experimental |
| [0005 language](0005-python.md) | Accepted |
| [0006 licensing](0006-licensing.md) | Accepted for original work; dependency release gate unresolved |
| [0007 device responsibilities](0007-phone-device.md) | Accepted principle; hardware selection Proposed |
| [0008 name](0008-working-name.md) | Accepted working name; clearance unresolved |
| [0009 pinned local signature envelope](0009-authenticated-envelope.md) | Experimental |
| [0010 production transport adapter](0010-production-transport-adapter.md) | Accepted; superseded as MVP bearer by 0011 |
| [0011 dull custom LoRa transport](0011-custom-lora-transport.md) | Accepted; board bearer bench-validated |
| [0012 onboard GNSS time and location](0012-gnss-time-location.md) | Accepted direction; L76K modules fitted, hardware validation under way |
| [0013 BLE pairing and ownership](0013-ble-pairing-ownership.md) | Accepted direction; pair exchange made authenticated by 0014 |
| [0014 authenticated BLE pairing](0014-authenticated-ble-pairing.md) | Accepted direction; implemented + host/bench-proven; button confirmation + numeric comparison bench-verified at radio level |
