"""Wawet BLE pairing peripheral stub (Drive) - bench proof for card 16 (D07 / ADR 0013/0014).

Builds on the control-channel peripheral stub and wires in the AUTHENTICATED
pairing/session policy core (``wawet_pairing.PairingManager``) over the v2
``KeyRegistry``. A deliberate button press opens a pairing window - the window-
open button is still a wiring step, so the harness simulates it by calling
``open_window()`` at startup - and the window issues a fresh random nonce
exposed on the Nonce characteristic. The per-pairing owner confirmation (R3-04)
IS wired to the onboard hardware: the LE-SC numeric-comparison number shows on
the SSD1306 OLED and the PRG button (GPIO0) gates ``gap_passkey`` + the
app-layer pair confirmation.

A framed pair command (op 0x02; body = 16-byte key_id + 32-byte secret + 8-byte
window nonce) on the Command characteristic pins that owner key, but only while
the window is open AND the frame carries the current nonce (freshness - a frame
captured from an earlier window cannot replay). Re-provisioning an existing
key_id would additionally require a proof of the old secret (enforced by the
policy core). A status byte returns on Result: 0x00 paired, 0x01 no window,
0x02 list full, 0x03 bad frame, 0x04 pair rejected (stale nonce / missing proof /
tombstoned / low entropy).

Bench simplification: after a successful pair the peripheral self-proofs the
connect step (it holds the secret it just pinned). The phone->drive connect
authentication itself is proven at policy level in ``tests/test_wawet_pairing.py``
(the F-03 regression pins); this harness proves the BLE wiring + nonce binding.

Run on one board; pair it with ``test_ble_pairing_central.py`` on another.
Emits 2.4 GHz BLE advertising (BLE use maintainer-authorised 19 Dec 2026).
"""

import time

import bluetooth
from machine import Pin
from wawet_display import OledDisplay
from wawet_pairing import CONNECT_DOMAIN, PairingError, PairingManager
from wawet_reassembly import PairReassembler, ReassemblyError
from wawet_sec import KeyRegistry, _tag

# IRQ event codes - not in the bluetooth module; defined as needed.
_IRQ_CENTRAL_CONNECT = 1
_IRQ_CENTRAL_DISCONNECT = 2
_IRQ_GATTS_WRITE = 3
_IRQ_ENCRYPTION_UPDATE = 28
_IRQ_GET_SECRET = 29
_IRQ_SET_SECRET = 30
_IRQ_PASSKEY_ACTION = 31

# LE-SC passkey action value for numeric comparison (R3-03); the bluetooth
# module does not export it - hardware-confirmed.
_PASSKEY_ACTION_NUMERIC_COMPARISON = 4

SVC_UUID = bluetooth.UUID("5e7c1000-6c7d-4c98-a278-1a7f2d34a001")
CAP_UUID = bluetooth.UUID("5e7c1001-6c7d-4c98-a278-1a7f2d34a001")
CMD_UUID = bluetooth.UUID("5e7c1002-6c7d-4c98-a278-1a7f2d34a001")
RES_UUID = bluetooth.UUID("5e7c1003-6c7d-4c98-a278-1a7f2d34a001")
NONCE_UUID = bluetooth.UUID("5e7c1004-6c7d-4c98-a278-1a7f2d34a001")

FRAME_VERSION = 1
OP_PAIR = 0x02
OP_RESULT = 0x80

STATUS_OK = 0x00
STATUS_NO_WINDOW = 0x01
STATUS_LIST_FULL = 0x02
STATUS_BAD_FRAME = 0x03
STATUS_PAIR_REJECTED = 0x04
STATUS_NOT_ENCRYPTED = 0x05
STATUS_NOT_AUTHENTICATED = 0x06

KEY_ID_LEN = 16
SECRET_LEN = 32
NONCE_LEN = 8
PAIR_BODY_LEN = KEY_ID_LEN + SECRET_LEN + NONCE_LEN  # 56

conn_handle = None
cmd_handle = None
res_handle = None
nonce_handle = None

# Pairing policy core + trust anchor. window_seconds is generous for the bench
# (the central connects and pairs inside it); the physical button is next.
registry = KeyRegistry()
pairing = PairingManager(registry, time.time, window_seconds=300, max_devices=8)

# Reassembly of the fragmented pair command, via the host-tested contract core
# (round-3 R3-01). The bench is a single in-flight transfer; a production Drive
# would key this by connection (round-3 R3-02).
rs = PairReassembler(time.ticks_ms)

# R2-01: link encryption state + in-RAM pairing-secret store. The stack queries
# GET_SECRET/SET_SECRET during the LE-SC exchange; handling them is required for
# pairing (and thus encryption) to complete. Bench keeps secrets in RAM; a
# production Drive persists bonded keys to NVS/flash.
link_encrypted = False
link_authenticated = False

# R3-04: per-pairing owner-confirmation state. The IRQ handler records an
# LE-SC numeric-comparison prompt; the main loop shows the number on the OLED
# and waits for the PRG button (GPIO0, press = GND) before answering
# gap_passkey. owner_confirmed gates the app-layer pair() and is single-use:
# cleared on connect/disconnect and consumed by the next pairing attempt.
BUTTON_PIN = 0
NC_BUTTON_TIMEOUT_MS = 30000
_nc_pending = False
_nc_number = 0
_nc_conn = None
_nc_action = 0
owner_confirmed = False

# Drive-side confirmation hardware: the onboard SSD1306 OLED shows the
# numeric-comparison number for the owner to compare with the phone; the PRG
# button (GPIO0) is the confirm action. Init is fault-tolerant so a board
# without the display module still runs (the button gate remains).
try:
    oled = OledDisplay()
    print("PERIPH_OLED_READY")
except Exception as exc:  # board-specific exception types are not portable
    oled = None
    print("PERIPH_OLED_UNAVAILABLE", exc)

_secret_store = {}
_secret_lists = {}


def _get_secret(sec_type, index, key):
    if key is None:
        lst = _secret_lists.get(sec_type)
        if lst is not None and index < len(lst):
            return lst[index]
        return None
    return _secret_store.get((sec_type, bytes(key)))


def _set_secret(sec_type, key, value):
    kb = bytes(key)
    vb = bytes(value)
    _secret_store[(sec_type, kb)] = vb
    lst = _secret_lists.get(sec_type)
    if lst is None:
        lst = []
        _secret_lists[sec_type] = lst
    lst.append(vb)
    return True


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


def _wait_for_button(timeout_ms):
    """Poll the PRG button (GPIO0, press pulls to GND) with debounce."""
    btn = Pin(BUTTON_PIN, Pin.IN, Pin.PULL_UP)
    end = time.ticks_add(time.ticks_ms(), timeout_ms)
    while time.ticks_diff(end, time.ticks_ms()) > 0:
        if btn.value() == 0:
            time.sleep_ms(50)  # debounce: confirm the level is stable
            if btn.value() == 0:
                return True
        time.sleep_ms(20)
    return False


def handle_command(cmd):
    global owner_confirmed
    if len(cmd) < 8:
        send_result(0, STATUS_BAD_FRAME)
        return
    op = cmd[1]
    req_id = (cmd[2] << 8) | cmd[3]
    # R2-01 + R3-06: EVERY Command write requires an encrypted link (LE Secure
    # Connections); the gate sits before op dispatch so no op rides cleartext.
    if not link_encrypted:
        print("PERIPH_PAIR_REJECTED", "link_not_encrypted")
        send_result(req_id, STATUS_NOT_ENCRYPTED)
        return
    # R3-03: require an AUTHENTICATED link (LE-SC numeric comparison), not just
    # encryption. A Just Works link (auth=0) is a pairing downgrade: refuse it.
    if not link_authenticated:
        print("PERIPH_PAIR_REJECTED", "link_not_authenticated")
        send_result(req_id, STATUS_NOT_AUTHENTICATED)
        return
    if op != OP_PAIR:
        # R3-06: reject unknown ops rather than acking them over the wire.
        print("PERIPH_UNKNOWN_OP", op)
        send_result(req_id, STATUS_BAD_FRAME)
        return
    total_len = (cmd[4] << 8) | cmd[5]
    offset = (cmd[6] << 8) | cmd[7]
    chunk = cmd[8:]
    # R3-01: the contract core caps the total, bounds each fragment and enforces
    # timeout/version/replay before anything is allocated or used.
    try:
        body = rs.feed(cmd[0], req_id, total_len, offset, chunk)
    except ReassemblyError as exc:
        print("PERIPH_REASSEMBLY_REJECTED", str(exc))
        send_result(req_id, STATUS_BAD_FRAME)
        return
    if body is None:
        received, total = rs.progress()
        print("PERIPH_FRAG", "offset", offset, "received", received, "of", total)
        return
    if len(body) < PAIR_BODY_LEN:
        print("PERIPH_BAD_TOTAL", len(body))
        send_result(req_id, STATUS_BAD_FRAME)
        return
    key_id = body[:KEY_ID_LEN]
    secret = body[KEY_ID_LEN : KEY_ID_LEN + SECRET_LEN]
    nonce = body[KEY_ID_LEN + SECRET_LEN : PAIR_BODY_LEN]
    try:
        # Nonce-bound pair; R3-04 requires the owner's button confirmation for
        # THIS pairing (single-use: one press confirms exactly one pairing).
        # A re-provision would additionally need proof of the old secret.
        confirmed = owner_confirmed
        owner_confirmed = False
        pairing.pair(key_id, secret, nonce, None, owner_confirmed=confirmed)
        # Bench simplification: self-proof the connect step (see module docstring).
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
    global conn_handle, link_encrypted, link_authenticated
    global _nc_pending, _nc_number, _nc_conn, _nc_action, owner_confirmed
    if event == _IRQ_CENTRAL_CONNECT:
        conn_handle, _addr_type, _addr = data
        # R3-05: fail closed on a fresh connection - never carry stale encryption
        # state; R3-02: clear any pending reassembly; R3-04: a new connection
        # never inherits the previous one's owner confirmation.
        link_encrypted = False
        link_authenticated = False
        owner_confirmed = False
        rs.reset()
        print("PERIPH_CONNECTED")
    elif event == _IRQ_CENTRAL_DISCONNECT:
        conn_handle = None
        link_encrypted = False
        link_authenticated = False
        owner_confirmed = False
        rs.reset()  # R3-02: disconnect clears pending reassembly state.
        print("PERIPH_DISCONNECTED")
    elif event == _IRQ_GATTS_WRITE:
        _conn, attr_handle = data
        if attr_handle == cmd_handle and cmd_handle is not None:
            cmd = bytes(ble.gatts_read(cmd_handle))
            print("PERIPH_GOT_CMD", cmd.hex())
            handle_command(cmd)
    elif event == _IRQ_ENCRYPTION_UPDATE:
        _ch, enc, auth, _bonded, _key_size = data
        link_encrypted = bool(enc)
        link_authenticated = bool(auth)
        print("PERIPH_ENCRYPTION_UPDATE", "enc", enc, "auth", auth)
    elif event == _IRQ_PASSKEY_ACTION:
        _ch, action, passkey = data
        if action == _PASSKEY_ACTION_NUMERIC_COMPARISON:
            # R3-03/R3-04: the stack derives the 6-digit number from the LE-SC
            # session, so it is bound to THIS pairing - a relay MITM would show
            # a DIFFERENT number on the owner's devices and the owner rejects.
            # Record the prompt here (IRQ context must stay short); the main
            # loop shows the number on the OLED and waits for the owner's
            # button press before answering gap_passkey - the Drive-side
            # per-pairing owner confirmation (R3-04).
            _nc_pending = True
            _nc_number = passkey
            _nc_conn = _ch
            _nc_action = action
            print("PERIPH_NC_NUMBER", passkey)
        else:
            print("PERIPH_PASSKEY_ACTION", "action", action, "passkey", passkey)
    elif event == _IRQ_GET_SECRET:
        sec_type, index, key = data
        result = _get_secret(sec_type, index, key)
        print("PERIPH_GET_SECRET", sec_type, index, "found", result is not None)
        return result
    elif event == _IRQ_SET_SECRET:
        sec_type, key, value = data
        ok = _set_secret(sec_type, key, value)
        print("PERIPH_SET_SECRET", sec_type, "ok", ok)
        return ok


ble = bluetooth.BLE()
ble.active(True)
ble.config(gap_name="Wawet-Drive")
# R2-01 + R3-03: LE Secure Connections with MITM protection via authenticated
# Numeric Comparison. io=1 (DisplayYesNo) + mitm=True makes the stack run
# numeric comparison: the LE-SC session derives a 6-digit confirmation number,
# shown on the Drive OLED for the owner to confirm with the button, so the pair
# secret rides an encrypted AND authenticated link. The bench prints the number
# + auto-confirms (the physical button/OLED is the wiring step).
ble.config(bond=False, mitm=True, le_secure=True, io=1)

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

# Simulated button press: open the pairing window and expose its fresh nonce so
# the central can bind it into the pair frame.
pairing.open_window()
ble.gatts_write(nonce_handle, pairing.window_nonce())
print("PERIPH_WINDOW_OPEN", pairing.pairing_open())

ADV = bytes((0x02, 0x01, 0x06, 0x0C, 0x09)) + b"Wawet-Drive"
ble.gap_advertise(100000, adv_data=ADV, connectable=True)
ble.irq(bt_irq)
print("PERIPH_READY")

# Bounded advertising window so the bench harness always exits cleanly after the
# central has had time to pair (a production Drive would advertise until power-off).
# Extended to 240 s for the phone bench: a human confirms the numeric comparison
# on the phone, which needs more time than the board-to-board runs.
_window_end = time.ticks_ms() + 240000
while time.ticks_diff(time.ticks_ms(), _window_end) < 0:
    if _nc_pending:
        # R3-04: show the session-bound number for the owner to compare with
        # the phone's dialog, then wait for the Drive button. A press answers
        # gap_passkey(1) AND sets owner_confirmed for the app-layer pair();
        # no press within the timeout cancels the pairing (gap_passkey(0)).
        _nc_pending = False
        number = _nc_number
        conn = _nc_conn
        action = _nc_action
        if oled is not None:
            oled.show("WAWET PAIRING", "%06d" % number, "PRESS BUTTON")
        print("PERIPH_NC_WAIT_BUTTON", number)
        if _wait_for_button(NC_BUTTON_TIMEOUT_MS):
            try:
                ble.gap_passkey(conn, action, 1)
            except OSError:
                # Central already dropped the link; the confirmation is moot.
                print("PERIPH_NC_LINK_DROPPED", number)
            else:
                owner_confirmed = True
                print("PERIPH_NC_CONFIRMED", number)
                if oled is not None:
                    oled.show("WAWET PAIRING", "CONFIRMED", "")
        else:
            try:
                ble.gap_passkey(conn, action, 0)
            except OSError:
                print("PERIPH_NC_LINK_DROPPED", number)
            else:
                print("PERIPH_NC_REJECTED_TIMEOUT", number)
                if oled is not None:
                    oled.show("WAWET PAIRING", "REJECTED", "NO BUTTON")
    time.sleep_ms(50)
print("PERIPH_WINDOW_END")
