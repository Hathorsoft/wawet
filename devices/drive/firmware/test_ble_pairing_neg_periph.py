"""Wawet BLE pairing negative-test peripheral (Drive) - bench for card 16 / D07.

Companion to ``test_ble_pairing_neg_central.py``. Like the positive pairing
peripheral, but the pairing window starts CLOSED (no simulated button press),
and it accepts a test-prep command (op 0x10) that opens the window, publishes
its fresh nonce and fills the trusted-phone list, so a single board-to-board run
can exercise the D07 rejection paths over real BLE:

* pair outside the window        -> status 0x01 (no window)
* pair with the list full        -> status 0x02 (list full)
* malformed / short pair frame   -> status 0x03 (bad frame)
* pair with a stale/weak creds   -> status 0x04 (pair rejected)

The pair frame body is 16-byte key_id + 32-byte secret + 8-byte window nonce
(56 bytes); the central reads the nonce from the Nonce characteristic and binds
it, so a frame captured from an earlier window cannot replay. Statuses return on
the Result characteristic exactly as in the positive stub.
Emits 2.4 GHz BLE advertising (BLE use maintainer-authorised 19 Dec 2026).
"""

import time

import bluetooth
from wawet_pairing import CONNECT_DOMAIN, PairingError, PairingManager
from wawet_sec import KeyRegistry, _tag

# IRQ event codes - not in the bluetooth module; defined as needed.
_IRQ_CENTRAL_CONNECT = 1
_IRQ_CENTRAL_DISCONNECT = 2
_IRQ_GATTS_WRITE = 3

SVC_UUID = bluetooth.UUID("5e7c1000-6c7d-4c98-a278-1a7f2d34a001")
CAP_UUID = bluetooth.UUID("5e7c1001-6c7d-4c98-a278-1a7f2d34a001")
CMD_UUID = bluetooth.UUID("5e7c1002-6c7d-4c98-a278-1a7f2d34a001")
RES_UUID = bluetooth.UUID("5e7c1003-6c7d-4c98-a278-1a7f2d34a001")
NONCE_UUID = bluetooth.UUID("5e7c1004-6c7d-4c98-a278-1a7f2d34a001")

FRAME_VERSION = 1
OP_PAIR = 0x02
OP_PREPARE = 0x10  # test control: open the window and fill the trusted list
OP_RESULT = 0x80

STATUS_OK = 0x00
STATUS_NO_WINDOW = 0x01
STATUS_LIST_FULL = 0x02
STATUS_BAD_FRAME = 0x03
STATUS_PAIR_REJECTED = 0x04

KEY_ID_LEN = 16
SECRET_LEN = 32
NONCE_LEN = 8
PAIR_BODY_LEN = KEY_ID_LEN + SECRET_LEN + NONCE_LEN  # 56

conn_handle = None
cmd_handle = None
res_handle = None
nonce_handle = None

# Pairing policy core + trust anchor. The window starts CLOSED for the negative
# tests; the central opens it (and fills the list) via the op 0x10 prep command.
registry = KeyRegistry()
pairing = PairingManager(registry, time.time, window_seconds=300, max_devices=8)

# Reassembly state for the fragmented pair command (bench: a single in-flight
# transfer; a production Drive would key this by connection and request id).
pair_buf = bytearray()
pair_total = 0
pair_next = 0


def _u16be(n):
    return bytes(((n >> 8) & 0xFF, n & 0xFF))


def _prep_secret(i):
    # VARIED 32-byte secret for prep key i (passes the pair() entropy floor,
    # which rejects degenerate all-equal-byte secrets; adversarial review F-05).
    return bytes([((i * 31 + j * 17) % 251) + 1 for j in range(SECRET_LEN)])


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
    if op == OP_PREPARE:
        # Test control: open the window, publish its nonce, and fill the trusted
        # list to max_devices so the next pair attempt is rejected for a full
        # list, not no window.
        pairing.open_window()
        ble.gatts_write(nonce_handle, pairing.window_nonce())
        for i in range(pairing.max_devices):
            try:
                pairing.pair(
                    bytes([0xE0 + i]) * KEY_ID_LEN,
                    _prep_secret(i),
                    pairing.window_nonce(),
                    None,
                    owner_confirmed=True,
                )
            except PairingError:
                pass
        print("PERIPH_PREPARED", "trusted", len(pairing.trusted()))
        send_result(req_id, STATUS_OK)
        return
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
    if pair_total < PAIR_BODY_LEN:
        print("PERIPH_BAD_TOTAL", pair_total)
        send_result(req_id, STATUS_BAD_FRAME)
        pair_total = 0
        pair_next = 0
        return
    key_id = bytes(pair_buf[:KEY_ID_LEN])
    secret = bytes(pair_buf[KEY_ID_LEN : KEY_ID_LEN + SECRET_LEN])
    nonce = bytes(pair_buf[KEY_ID_LEN + SECRET_LEN : PAIR_BODY_LEN])
    pair_total = 0
    pair_next = 0
    try:
        # Test-control confirmation: this harness proves the pairing-level
        # rejections (no window / list full), so the owner-confirmation gate is
        # satisfied here to let those checks fire (R3-04).
        pairing.pair(key_id, secret, nonce, None, owner_confirmed=True)
        # Bench simplification: self-proof the connect step (positive-stub note).
        challenge = pairing.issue_connect_challenge()
        proof = _tag(secret, CONNECT_DOMAIN + challenge)
        pairing.connect(key_id, challenge, proof)
    except PairingError as exc:
        msg = str(exc)
        if "no open pairing window" in msg:
            print("PERIPH_PAIR_REJECTED", "no_window")
            send_result(req_id, STATUS_NO_WINDOW)
        elif "list is full" in msg:
            print("PERIPH_PAIR_REJECTED", "list_full")
            send_result(req_id, STATUS_LIST_FULL)
        else:
            print("PERIPH_PAIR_REJECTED", msg)
            send_result(req_id, STATUS_PAIR_REJECTED)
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
                (NONCE_UUID, bluetooth.FLAG_READ),
            ),
        ),
    )
)
cap_handle, cmd_handle, res_handle, nonce_handle = handles[0]
print("PERIPH_HANDLES", cap_handle, cmd_handle, res_handle, nonce_handle)

ble.gatts_write(cap_handle, bytes((1, 1, 0x00, 0x01, 0x02, 0x00, 0x00, 0x00)))

# Negative-test peripheral: the pairing window starts CLOSED (no button press).
print("PERIPH_WINDOW_CLOSED", pairing.pairing_open())

ADV = bytes((0x02, 0x01, 0x06, 0x0C, 0x09)) + b"Wawet-Drive"
ble.gap_advertise(100000, adv_data=ADV, connectable=True)
ble.irq(bt_irq)
print("PERIPH_READY")

# Bounded advertising window (longer than the positive stub: the negative run
# walks four command/result steps). Exits cleanly after the window elapses.
_window_end = time.ticks_ms() + 150000
while time.ticks_diff(time.ticks_ms(), _window_end) < 0:
    time.sleep_ms(200)
print("PERIPH_WINDOW_END")
