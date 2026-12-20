"""Wawet BLE pairing negative-test central - bench for card 16 / D07 / ADR 0013/0014.

Plays the phone role against ``test_ble_pairing_neg_periph.py`` and exercises the
D07 rejection paths over real BLE in one board-to-board run:

  step 0: pair outside the window        -> expect status 0x01 (no window)
  step 1: prep (op 0x10) opens the window and fills the trusted list
                                          -> expect status 0x00 (ok)
  step 2: pair with a STALE window nonce -> expect status 0x04 (pair rejected)
  step 3: malformed short pair frame     -> expect status 0x03 (bad frame)

Step 2 is the authenticated-pairing freshness proof (adversarial review F-02):
after the prep step opens a window with a fresh random nonce, a pair frame
carrying a stale/wrong nonce is rejected before it can provision anything. The
trusted-list-full path (0x02) stays covered by ``tests/test_wawet_pairing.py``
and was bench-proven before the protocol change; the pair frame body is now
16-byte key_id + 32-byte secret + 8-byte nonce (56 bytes), sent as fragments
under the default ~20-byte BLE payload. Prints NEG_* PASS/FAIL + a verdict.
Emits 2.4 GHz BLE scanning/connection (maintainer authorised 19 Dec 2026).
"""

import time

import bluetooth

# IRQ event codes - not in the bluetooth module; defined as needed.
_IRQ_SCAN_RESULT = 5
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
OP_PREPARE = 0x10
OP_RESULT = 0x80
STATUS_OK = 0x00
STATUS_NO_WINDOW = 0x01
STATUS_LIST_FULL = 0x02
STATUS_BAD_FRAME = 0x03
STATUS_PAIR_REJECTED = 0x04
REQ_ID = 1
FRAG_SIZE = 10
SECRET_LEN = 32
NONCE_LEN = 8

state = "SCAN"
conn = None
svc_start = 0
svc_end = 0
cmd_handle = 0
res_handle = 0
retry = 0
done = False
step = 0
step_frags = []
frag_index = 0
expected_status = 0
neg = {}


def _u16be(n):
    return bytes(((n >> 8) & 0xFF, n & 0xFF))


def _bench_key():
    # Deterministic bench owner key with a VARIED secret (function-local; never
    # real). The secret bytes vary with i so they pass the pair() entropy floor.
    key_id = bytes([0xC1]) * 16
    secret = bytes([((i * 17) % 251) + 1 for i in range(SECRET_LEN)])
    return key_id, secret


def _header(op, total_len, offset):
    # 8-byte header: ver, op, req_id, total_len, offset (big endian).
    return (
        bytes((FRAME_VERSION, op, (REQ_ID >> 8) & 0xFF, REQ_ID & 0xFF))
        + _u16be(total_len)
        + _u16be(offset)
    )


def _pair_frags(nonce):
    key_id, secret = _bench_key()
    body = key_id + secret + nonce  # 56 bytes, nonce-bound
    frags = []
    offset = 0
    while offset < len(body):
        chunk = body[offset : offset + FRAG_SIZE]
        frags.append(_header(OP_PAIR, len(body), offset) + chunk)
        offset += FRAG_SIZE
    return frags


# Scenario steps: (fragment list, expected Result status, label). Order matters -
# the peripheral's window/list state carries over between steps, which is what
# makes each rejection fire in turn. Step 2 reuses a stale nonce on purpose: the
# prep step opened a window with a fresh random nonce, so this wrong nonce must
# be rejected (freshness / adversarial review F-02).
STEPS = [
    (_pair_frags(bytes(NONCE_LEN)), STATUS_NO_WINDOW, "S1_no_window"),
    ([_header(OP_PREPARE, 0, 0)], STATUS_OK, "S2_prep"),
    (
        _pair_frags(bytes([0xAA]) * NONCE_LEN),
        STATUS_PAIR_REJECTED,
        "S2_stale_nonce",
    ),
    ([_header(OP_PAIR, 10, 0) + bytes([0xC1]) * 10], STATUS_BAD_FRAME, "S3_bad_frame"),
]


def send_fragment():
    global state
    print("CENTRAL_SEND_FRAG", "step", step, "frag", frag_index, "of", len(step_frags))
    ble.gattc_write(conn, cmd_handle, step_frags[frag_index], 1)
    state = "FRAG"


def start_step():
    global step_frags, frag_index, expected_status, retry
    step_frags, expected_status, _label = STEPS[step]
    frag_index = 0
    retry = 0
    send_fragment()


def check_result(d, via):
    global step, done, retry
    # The peripheral delivers each result twice (attribute write + notify); only
    # the first delivery while READING is processed, so a step cannot double-advance.
    if state != "READING":
        return
    print("CENTRAL_RESULT", via, d.hex())
    # Result: 8-byte header + 1-byte status; op 0x80 echoes the request id.
    if len(d) >= 9 and d[1] == OP_RESULT and d[2] == 0x00 and d[3] == REQ_ID:
        status = d[8]
        label = STEPS[step][2]
        ok = status == expected_status
        neg[label] = ok
        print(
            "NEG_STEP",
            label,
            "status",
            status,
            "expected",
            expected_status,
            "PASS" if ok else "FAIL",
        )
        step += 1
        if step < len(STEPS):
            start_step()
        else:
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
    global retry, done, frag_index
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
            start_step()
    elif event == _IRQ_GATTC_WRITE_DONE:
        _c, _vh, status = data
        print("CENTRAL_WRITE_DONE", "status", status, "frag", frag_index)
        frag_index += 1
        if frag_index < len(step_frags):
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
while not done and time.ticks_diff(time.ticks_ms(), start) < 90000:
    time.sleep_ms(100)

try:
    ble.gap_scan(None)
except Exception:
    pass

s1 = neg.get("S1_no_window", False)
prep = neg.get("S2_prep", False)
stale = neg.get("S2_stale_nonce", False)
s3 = neg.get("S3_bad_frame", False)
all_ok = s1 and prep and stale and s3
print("NEG_S1_no_window", "PASS" if s1 else "FAIL")
print("NEG_S2_prep", "PASS" if prep else "FAIL")
print("NEG_S2_stale_nonce", "PASS" if stale else "FAIL")
print("NEG_S3_bad_frame", "PASS" if s3 else "FAIL")
print("NEG_DONE", "all_ok", all_ok, "steps_done", step)
print("BLE_NEG_EXIT", 0 if all_ok else 1)
