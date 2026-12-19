"""Wawet BLE GATT central stub - bench proof for card 16.

Scans for the 'Wawet-Drive' peripheral, connects, discovers the prototype
control service, finds the Command + Result characteristic handles, writes a
framed read-config command (op 0x01, request id 1) to Command, and verifies the
Result (op 0x80, same request id) via notify and/or read. Prints PASS/FAIL.
Bench stub; emits 2.4 GHz BLE scanning/connection (maintainer authorised
19 Dec 2026).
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

state = "SCAN"
conn = None
svc_start = 0
svc_end = 0
cmd_handle = 0
res_handle = 0
retry = 0
result_ok = False
done = False


def bt_irq(event, data):
    global state, conn, svc_start, svc_end, cmd_handle, res_handle
    global retry, result_ok, done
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
            # Framed read-config command: ver=1, op=0x01, req_id=1, len=0, off=0.
            cmd = bytes((1, 0x01, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00))
            ble.gattc_write(conn, cmd_handle, cmd, 1)
            state = "WRITING"
    elif event == _IRQ_GATTC_WRITE_DONE:
        _c, _vh, status = data
        print("CENTRAL_WRITE_DONE", "status", status)
        ble.gattc_read(conn, res_handle)
        state = "READING"
    elif event == _IRQ_GATTC_READ_RESULT:
        _c, _vh, char_data = data
        d = bytes(char_data)
        print("CENTRAL_READ_RESULT", d.hex())
        if len(d) >= 4 and d[1] == 0x80 and d[2] == 0x00 and d[3] == 0x01:
            result_ok = True
            print("CENTRAL_PASS", "result correlates to request 1")
        else:
            retry += 1
            if retry <= 8:
                ble.gattc_read(conn, res_handle)
            else:
                print("CENTRAL_FAIL", "no correlated result after", retry, "reads")
                done = True
    elif event == _IRQ_GATTC_NOTIFY:
        _c, _vh, notify_data = data
        d = bytes(notify_data)
        print("CENTRAL_NOTIFY", d.hex())
        if len(d) >= 4 and d[1] == 0x80 and d[2] == 0x00 and d[3] == 0x01:
            result_ok = True
            print("CENTRAL_PASS", "notify correlates to request 1")
            done = True


ble = bluetooth.BLE()
ble.active(True)
ble.irq(bt_irq)
print("CENTRAL_START")
ble.gap_scan(20000, 160000, 80000)

start = time.ticks_ms()
while not done and time.ticks_diff(time.ticks_ms(), start) < 35000:
    time.sleep_ms(100)

try:
    ble.gap_scan(None)
except Exception:
    pass
print("CENTRAL_DONE", "result_ok", result_ok, "state", state)
print("BLE_CENTRAL_EXIT", 0 if result_ok else 1)
