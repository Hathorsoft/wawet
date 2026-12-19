"""Wawet BLE GATT peripheral stub (Drive) - bench proof for card 16.

Advertises as 'Wawet-Drive' and registers the prototype control service
5e7c1000-6c7d-4c98-a278-1a7f2d34a001 with:
  - Capabilities 5e7c1001-...  (read)        fixed 8-byte structure
  - Command      5e7c1002-...  (write)       framed command in
  - Result       5e7c1003-...  (read+notify) framed result out
On a framed command write to Command, builds a result (op 0x80, echoing the
request id) and stores + notifies it on Result. Bench stub to prove the GATT
control-channel mechanics, not a production control protocol.

Emits 2.4 GHz BLE advertising (maintainer-authorised 19 Dec 2026).
"""

import time

import bluetooth

# IRQ event codes - NOT included in the bluetooth module (per MicroPython docs);
# defined here as needed.
_IRQ_CENTRAL_CONNECT = 1
_IRQ_CENTRAL_DISCONNECT = 2
_IRQ_GATTS_WRITE = 3

# Prototype UUIDs (project-chosen, not Bluetooth SIG assigned).
SVC_UUID = bluetooth.UUID("5e7c1000-6c7d-4c98-a278-1a7f2d34a001")
CAP_UUID = bluetooth.UUID("5e7c1001-6c7d-4c98-a278-1a7f2d34a001")
CMD_UUID = bluetooth.UUID("5e7c1002-6c7d-4c98-a278-1a7f2d34a001")
RES_UUID = bluetooth.UUID("5e7c1003-6c7d-4c98-a278-1a7f2d34a001")

FRAME_VERSION = 1
OP_RESULT = 0x80

conn_handle = None
cmd_handle = None
res_handle = None


def _u16be(n):
    return bytes(((n >> 8) & 0xFF, n & 0xFF))


def build_result(req_id, body):
    # 8-byte header: version, op, req_id, total_len, offset - all big endian.
    return bytes((FRAME_VERSION, OP_RESULT)) + _u16be(req_id) + _u16be(len(body)) + _u16be(0) + body


def bt_irq(event, data):
    global conn_handle
    if event == _IRQ_CENTRAL_CONNECT:
        conn_handle, _addr_type, _addr = data
        print("PERIPH_CONNECTED")
    elif event == _IRQ_CENTRAL_DISCONNECT:
        conn_handle = None
        print("PERIPH_DISCONNECTED")
    elif event == _IRQ_GATTS_WRITE:
        _conn, attr_handle = data
        if attr_handle == cmd_handle and cmd_handle is not None:
            cmd = bytes(ble.gatts_read(cmd_handle))
            print("PERIPH_GOT_CMD", cmd.hex())
            req_id = ((cmd[2] << 8) | cmd[3]) if len(cmd) >= 4 else 0
            result = build_result(req_id, bytes((0x00,)))  # status OK
            ble.gatts_write(res_handle, result)
            if conn_handle is not None:
                ble.gatts_notify(conn_handle, res_handle)
            print("PERIPH_SENT_RESULT", result.hex())


ble = bluetooth.BLE()
ble.active(True)
ble.config(gap_name="Wawet-Drive")

# Register services BEFORE advertising (docs: advertising must be stopped first).
handles = ble.gatts_register_services(
    (
        (
            SVC_UUID,
            (
                (CAP_UUID, bluetooth.FLAG_READ),
                (CMD_UUID, bluetooth.FLAG_WRITE),
                (RES_UUID, bluetooth.FLAG_READ | bluetooth.FLAG_NOTIFY),
            ),
        ),
    )
)
cap_handle, cmd_handle, res_handle = handles[0]
print("PERIPH_HANDLES", cap_handle, cmd_handle, res_handle)

# Preset the fixed Capabilities value: uint8 ble_ver(1), uint8 role(1=Drive),
# uint16 event bitset (bit0=v1), uint16 max message (512), uint16 feature (0).
ble.gatts_write(cap_handle, bytes((1, 1, 0x00, 0x01, 0x02, 0x00, 0x00, 0x00)))

# Advertise: AD flags + complete local name "Wawet-Drive".
ADV = bytes((0x02, 0x01, 0x06, 0x0C, 0x09)) + b"Wawet-Drive"
ble.gap_advertise(100000, adv_data=ADV, connectable=True)
ble.irq(bt_irq)
print("PERIPH_READY")

while True:
    time.sleep_ms(200)
