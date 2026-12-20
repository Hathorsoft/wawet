"""Wawet BLE pairing peripheral stub (Drive) - bench proof for card 16 (D07 / ADR 0013).

Builds on the control-channel peripheral stub and wires in the pairing/session
policy core (``wawet_pairing.PairingManager``) over the v2 ``KeyRegistry``. A
deliberate button press opens a pairing window - here simulated by the harness
calling ``open_window()`` at startup, because the physical GPIO button is the
next wiring step - and a framed pair command (op 0x02; body = 16-byte key_id +
32-byte secret) on the Command characteristic pins that owner key and makes it
the active session, but only while the window is open. A status byte returns on
Result: 0x00 paired, 0x01 no window, 0x02 list full, 0x03 bad frame.

Run on one board; pair it with ``test_ble_pairing_central.py`` on another.
Emits 2.4 GHz BLE advertising (BLE use maintainer-authorised 19 Dec 2026).
"""

import time

import bluetooth
from wawet_pairing import PairingError, PairingManager
from wawet_sec import KeyRegistry

# IRQ event codes - not in the bluetooth module; defined as needed.
_IRQ_CENTRAL_CONNECT = 1
_IRQ_CENTRAL_DISCONNECT = 2
_IRQ_GATTS_WRITE = 3

SVC_UUID = bluetooth.UUID("5e7c1000-6c7d-4c98-a278-1a7f2d34a001")
CAP_UUID = bluetooth.UUID("5e7c1001-6c7d-4c98-a278-1a7f2d34a001")
CMD_UUID = bluetooth.UUID("5e7c1002-6c7d-4c98-a278-1a7f2d34a001")
RES_UUID = bluetooth.UUID("5e7c1003-6c7d-4c98-a278-1a7f2d34a001")

FRAME_VERSION = 1
OP_PAIR = 0x02
OP_RESULT = 0x80

STATUS_OK = 0x00
STATUS_NO_WINDOW = 0x01
STATUS_LIST_FULL = 0x02
STATUS_BAD_FRAME = 0x03

KEY_ID_LEN = 16
SECRET_LEN = 32

conn_handle = None
cmd_handle = None
res_handle = None

# Pairing policy core + trust anchor. window_seconds is generous for the bench
# (the central connects and pairs inside it); the physical button is next.
registry = KeyRegistry()
pairing = PairingManager(registry, time.time, window_seconds=300, max_devices=8)

# Reassembly state for the fragmented pair command (bench: a single in-flight
# transfer; a production Drive would key this by connection and request id).
pair_buf = bytearray()
pair_total = 0
pair_next = 0


def _u16be(n):
    return bytes(((n >> 8) & 0xFF, n & 0xFF))


def build_result(req_id, status):
    # 8-byte header (ver, op, req_id, total_len, offset) + 1-byte status.
    return (
        bytes((FRAME_VERSION, OP_RESULT))
        + _u16be(req_id)
        + _u16be(1)
        + _u16be(0)
        + bytes((status,))
    )


def send_result(req_id, status):
    result = build_result(req_id, status)
    ble.gatts_write(res_handle, result)
    if conn_handle is not None:
        ble.gatts_notify(conn_handle, res_handle)
    print("PERIPH_SENT_RESULT", result.hex(), "status", status)


def handle_command(cmd):
    global pair_buf, pair_total, pair_next
    if len(cmd) < 8:
        send_result(0, STATUS_BAD_FRAME)
        return
    op = cmd[1]
    req_id = (cmd[2] << 8) | cmd[3]
    if op != OP_PAIR:
        # Non-pair op (e.g. read-config): acknowledge, as the control stub does.
        send_result(req_id, STATUS_OK)
        return
    total_len = (cmd[4] << 8) | cmd[5]
    offset = (cmd[6] << 8) | cmd[7]
    chunk = cmd[8:]
    # First fragment (or a changed total) starts a fresh reassembly buffer.
    if pair_total != total_len:
        pair_buf = bytearray(total_len)
        pair_total = total_len
        pair_next = 0
    if offset != pair_next:
        print("PERIPH_FRAG_GAP", "got", offset, "expected", pair_next)
        send_result(req_id, STATUS_BAD_FRAME)
        pair_total = 0
        pair_next = 0
        return
    pair_buf[offset : offset + len(chunk)] = chunk
    pair_next += len(chunk)
    print("PERIPH_FRAG", "offset", offset, "received", pair_next, "of", pair_total)
    if pair_next < pair_total:
        return
    if pair_total < KEY_ID_LEN + SECRET_LEN:
        print("PERIPH_BAD_TOTAL", pair_total)
        send_result(req_id, STATUS_BAD_FRAME)
        pair_total = 0
        pair_next = 0
        return
    key_id = bytes(pair_buf[:KEY_ID_LEN])
    secret = bytes(pair_buf[KEY_ID_LEN : KEY_ID_LEN + SECRET_LEN])
    pair_total = 0
    pair_next = 0
    try:
        pairing.pair(key_id, secret)
        pairing.connect(key_id)
    except PairingError:
        if pairing.pairing_open():
            print("PERIPH_PAIR_REJECTED list_full")
            send_result(req_id, STATUS_LIST_FULL)
        else:
            print("PERIPH_PAIR_REJECTED no_window")
            send_result(req_id, STATUS_NO_WINDOW)
        return
    print("PERIPH_PAIRED", key_id.hex(), "active", pairing.active() == key_id)
    send_result(req_id, STATUS_OK)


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
            handle_command(cmd)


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

ble.gatts_write(cap_handle, bytes((1, 1, 0x00, 0x01, 0x02, 0x00, 0x00, 0x00)))

# Simulated button press: open the pairing window so the central can pair.
pairing.open_window()
print("PERIPH_WINDOW_OPEN", pairing.pairing_open())

ADV = bytes((0x02, 0x01, 0x06, 0x0C, 0x09)) + b"Wawet-Drive"
ble.gap_advertise(100000, adv_data=ADV, connectable=True)
ble.irq(bt_irq)
print("PERIPH_READY")

# Bounded advertising window so the bench harness always exits cleanly after the
# central has had time to pair (a production Drive would advertise until power-off).
_window_end = time.ticks_ms() + 100000
while time.ticks_diff(time.ticks_ms(), _window_end) < 0:
    time.sleep_ms(200)
print("PERIPH_WINDOW_END")
