"""Fragmented pair-command reassembly for the Drive BLE peripheral.

Implements the reassembly contract in ``devices/drive/docs/ble-gatt.md``: one
request per connection, total <= MAX_TOTAL bytes, contiguous offsets with no
overlap, a five-second timeout, and rejection of gaps, wrong versions, changing
lengths and replayed completed request IDs; disconnect clears pending state.

Pure logic with an injected monotonic clock, so it is host-testable and carries
no BLE dependency. The peripheral harness feeds it fragments and acts on the
result. This replaces the inline reassembly that round-3 finding R3-01 flagged:
that allocated an uncapped, attacker-controlled buffer and grew past its
allocation on oversized fragments (a remotely-triggerable memory DoS).
"""

MAX_TOTAL = 512  # ble-gatt.md: at most 512 bytes per reassembled request.
TIMEOUT_MS = 5000  # ble-gatt.md: five-second reassembly timeout.
FRAME_VERSION = 1  # the only wire version the Drive accepts.


class ReassemblyError(ValueError):
    """A fragment violates the ble-gatt.md reassembly contract."""


class PairReassembler:
    """Reassemble one fragmented pair command for one connection.

    ``feed`` returns ``None`` while more fragments are needed and the assembled
    ``bytes`` body once the request is complete. It raises ``ReassemblyError``
    on any contract violation so the caller can map it to a status byte. Call
    ``reset`` on disconnect (or after an error) to clear pending state.
    """

    def __init__(self, clock, timeout_ms=TIMEOUT_MS, max_total=MAX_TOTAL, version=FRAME_VERSION):
        self._clock = clock
        self._timeout_ms = timeout_ms
        self._max_total = max_total
        self._version = version
        self._completed = set()
        self._buf = bytearray()
        self._total = 0
        self._next = 0
        self._req_id = 0
        self._started = 0

    def reset(self):
        """Drop any pending reassembly (disconnect, error, or completion)."""
        self._buf = bytearray()
        self._total = 0
        self._next = 0
        self._req_id = 0
        self._started = 0

    def progress(self):
        """(received, total) of the in-flight request, for bench logging."""
        return self._next, self._total

    def feed(self, version, req_id, total_len, offset, chunk):
        """Accept one fragment; return None (more needed) or the body bytes."""
        if version != self._version:
            raise ReassemblyError("wrong version")
        if req_id in self._completed:
            raise ReassemblyError("replayed request id")
        chunk = bytes(chunk)
        if len(chunk) == 0:
            raise ReassemblyError("empty fragment")
        if self._total != 0:
            # A request is in flight: enforce the timeout and a matching total.
            if self._clock() - self._started > self._timeout_ms:
                self.reset()
                raise ReassemblyError("reassembly timeout")
            if total_len != self._total:
                self.reset()
                raise ReassemblyError("changing length")
        else:
            # Fresh request: cap the total BEFORE allocating anything (R3-01).
            if total_len > self._max_total:
                raise ReassemblyError("total too large")
            if total_len < 1:
                raise ReassemblyError("empty total")
            self._buf = bytearray(total_len)
            self._total = total_len
            self._next = 0
            self._req_id = req_id
            self._started = self._clock()
        if offset != self._next:
            self.reset()
            raise ReassemblyError("gap or overlap")
        if offset + len(chunk) > self._total:
            self.reset()
            raise ReassemblyError("fragment overruns total")
        self._buf[offset : offset + len(chunk)] = chunk
        self._next += len(chunk)
        if self._next < self._total:
            return None
        body = bytes(self._buf)
        self._completed.add(self._req_id)
        self.reset()
        return body
