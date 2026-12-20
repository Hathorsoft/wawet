"""Wawet BLE pairing central stub - bench proof for card 16 (D07 / ADR 0013).

Plays the phone role against ``test_ble_pairing_periph.py``: scans for
'Wawet-Drive', connects, discovers the Command + Result handles, sends the
framed pair command (op 0x02) as a fragmented write - the 48-byte key body
(16-byte key_id + 32-byte secret) exceeds the default ~20-byte BLE payload,
so it travels in 12-byte chunks the peripheral reassembles - then verifies the
Result status (0x00 = paired). Prints PASS/FAIL.
Emits 2.4 GHz BLE scanning/connection (maintainer authorised 19 Dec 2026).
"""

import time

import bluetooth

# IRQ event codes - not in the bluetooth module; defined as needed.
_IRQ_SCAN_RESULT = 5
_IRQ_SCAN_DONE = 6
_IRQ_PERIPHERAL_CONNECT = 7
_IRQ_GATTC_SERVICE_RESULT = 9
_IRQ_GATTC_SERVICE_DONE = 10
_IRQ_GATTC_CHARACTERISTIC_RESULT = 11
_IRQ_GATTC_CHARACTERISTIC_DONE = 12
_IRQ_GATTC_READ_RESULT = 15
_IRQ_GATTC_WRITE_DONE = 17
_IRQ_GATTC_NOTIFY = 18

SVC_UUID = bluetooth.UUID("5e7c1000-6c7d-4c98-a278-1a7f2d34a001")
CMD_UUID = bluetooth.UUID("5e7c1002-6c7d-4c98-a278-1a7f2d34a001")
RES_UUID = bluetooth.UUID("5e7c1003-6c7d-4c98-a278-1a7f2d34a001")

NAME = b"Wawet-Drive"
FRAME_VERSION = 1
OP_PAIR = 0x02
OP_RESULT = 0x80
STATUS_OK = 0x00
REQ_ID = 1

state = "SCAN"
conn = None
svc_start = 0
svc_end = 0
cmd_handle = 0
res_handle = 0
retry = 0
result_ok = False
done = False
FRAG_SIZE = 10
pair_body = b""
frag_index = 0


def _u16be(n):
    return bytes(((n >> 8) & 0xFF, n & 0xFF))


def _bench_key():
    # Deterministic bench owner key (function-local construction; never real).
    return bytes([0xC1]) * 16, bytes([0xD2]) * 32


def start_pairing():
    global pair_body, frag_index
    key_id, secret = _bench_key()
    pair_body = key_id + secret  # 48 bytes
    frag_index = 0
    send_fragment()


def send_fragment():
    global state
    offset = frag_index * FRAG_SIZE
    chunk = pair_body[offset : offset + FRAG_SIZE]
    # 8-byte header: ver, op, req_id, total_len, offset (big endian).
    cmd = (
        bytes((FRAME_VERSION, OP_PAIR, (REQ_ID >> 8) & 0xFF, REQ_ID & 0xFF))
        + _u16be(len(pair_body))
        + _u16be(offset)
        + chunk
    )
    print("CENTRAL_SEND_FRAG", frag_index, "offset", offset, "len", len(chunk))
    ble.gattc_write(conn, cmd_handle, cmd, 1)
    state = "FRAG"


def check_result(d, via):
    global result_ok, done, retry
    print("CENTRAL_RESULT", via, d.hex())
    # Result: 8-byte header + 1-byte status; op 0x80 echoes the request id.
    if len(d) >= 9 and d[1] == OP_RESULT and d[2] == 0x00 and d[3] == REQ_ID:
        status = d[8]
        if status == STATUS_OK:
            result_ok = True
            print("CENTRAL_PAIR_PASS", "status paired via", via)
        else:
            print("CENTRAL_PAIR_FAIL", "status", status, "via", via)
        done = True
    else:
        retry += 1
        if retry <= 8:
            ble.gattc_read(conn, res_handle)
        else:
            print("CENTRAL_FAIL", "no correlated result after", retry, "reads")
            done = True


def bt_irq(event, data):
    global state, conn, svc_start, svc_end, cmd_handle, res_handle
    global retry, result_ok, done, frag_index
    if event == _IRQ_SCAN_RESULT:
        addr_type, addr, _adv_type, rssi, adv_data = data
        if state == "SCAN" and NAME in bytes(adv_data):
            print("CENTRAL_FOUND", bytes(addr).hex(), "rssi", rssi)
            ble.gap_scan(None)
            ble.gap_connect(addr_type, bytes(addr))
            state = "CONNECTING"
    elif event == _IRQ_PERIPHERAL_CONNECT:
        conn, _addr_type, _addr = data
        print("CENTRAL_CONNECTED")
        ble.gattc_discover_services(conn, SVC_UUID)
        state = "DISCOVER_SERVICES"
    elif event == _IRQ_GATTC_SERVICE_RESULT:
        _c, start_handle, end_handle, _uuid = data
        svc_start, svc_end = start_handle, end_handle
        print("CENTRAL_SERVICE", start_handle, end_handle)
    elif event == _IRQ_GATTC_SERVICE_DONE:
        print("CENTRAL_SERVICES_DONE")
        ble.gattc_discover_characteristics(conn, svc_start, svc_end, CMD_UUID)
        state = "DISCOVER_CMD"
    elif event == _IRQ_GATTC_CHARACTERISTIC_RESULT:
        _c, _end, value_handle, _props, _uuid = data
        if state == "DISCOVER_CMD":
            cmd_handle = value_handle
            print("CENTRAL_CMD_HANDLE", value_handle)
        elif state == "DISCOVER_RES":
            res_handle = value_handle
            print("CENTRAL_RES_HANDLE", value_handle)
    elif event == _IRQ_GATTC_CHARACTERISTIC_DONE:
        if state == "DISCOVER_CMD":
            ble.gattc_discover_characteristics(conn, svc_start, svc_end, RES_UUID)
            state = "DISCOVER_RES"
        elif state == "DISCOVER_RES":
            print("CENTRAL_HANDLES", "cmd", cmd_handle, "res", res_handle)
            start_pairing()
    elif event == _IRQ_GATTC_WRITE_DONE:
        _c, _vh, status = data
        print("CENTRAL_WRITE_DONE", "status", status, "frag", frag_index)
        frag_index += 1
        if pair_body and frag_index * FRAG_SIZE < len(pair_body):
            send_fragment()
        else:
            ble.gattc_read(conn, res_handle)
            state = "READING"
    elif event == _IRQ_GATTC_READ_RESULT:
        _c, _vh, char_data = data
        check_result(bytes(char_data), "read")
    elif event == _IRQ_GATTC_NOTIFY:
        _c, _vh, notify_data = data
        check_result(bytes(notify_data), "notify")


ble = bluetooth.BLE()
ble.active(True)
ble.irq(bt_irq)
print("CENTRAL_START")
ble.gap_scan(20000, 160000, 80000)

start = time.ticks_ms()
while not done and time.ticks_diff(time.ticks_ms(), start) < 40000:
    time.sleep_ms(100)

try:
    ble.gap_scan(None)
except Exception:
    pass
print("CENTRAL_DONE", "result_ok", result_ok, "state", state)
print("BLE_PAIRING_CENTRAL_EXIT", 0 if result_ok else 1)
