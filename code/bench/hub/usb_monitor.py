"""USB inventory and receive-only telemetry. No connection to the command worker."""

import re
import time
from collections import Counter

UNO_IDS = {(0x2341, 0x0001), (0x2341, 0x0043), (0x2341, 0x0243), (0x2A03, 0x0043)}
MEGA_IDS = {
    (0x2341, 0x0010),
    (0x2341, 0x0042),
    (0x2341, 0x0242),
    (0x2A03, 0x0010),
    (0x2A03, 0x0042),
}
BAUD = {"Uno": 9600, "Mega": 115200, "Pit": 115200}


def identify(port):
    pair = (port.vid, port.pid)
    if pair in UNO_IDS:
        return "Uno"
    if pair in MEGA_IDS:
        return "Mega"
    if pair == (0x303A, 0x1001):
        # ESP USB Serial/JTAG is shared across Espressif models. Treat as
        # a candidate only. A valid frame is required for station readings.
        return "Pit"
    if re.search(
        r"\b(?:ESP32[- ]?C6|NodeMCU)\b", port.description or "", re.IGNORECASE
    ):
        return "Pit"
    return ""


def receive(c, name, line, port):
    """Decode only station frames. Never log unrelated serial bytes or network details."""
    if not c.disconnected:
        return False
    seq = None
    if name == "Mega":
        match = re.fullmatch(r"(\d{1,10}),(-?\d{1,8}),([01]),([01])", line)
        if not match:
            return False
        seq, raw, stop, reset = map(int, match.groups())
        if seq <= c.seq.get(name, 0):
            return False
        c.raw = raw if -8388608 < raw < 8388607 else None
        c.estop = bool(stop)
        detail = f"#{seq} raw {raw}, stop {stop}, reset {reset}"
    elif name == "Uno":
        match = re.fullmatch(r"(?:LINK (\d{1,10})|OUTLET) ([ABC])", line)
        if not match:
            if line in ("READY", "FAULT LINK_LOST"):
                c.signal(name, "RX", f"{port} · {line}")
            return False
        if match[1]:
            seq = int(match[1])
            if seq <= c.seq.get(name, 0):
                return False
        c.outlet = match[2]
        detail = line
    elif name == "Pit":
        node = re.fullmatch(r"LEVEL (full|ok)  PUMP (on|off)(?:  WIFI .*)?", line)
        esp = re.fullmatch(
            r"Pump: (ON|OFF) \| Jar: (FULL|not full) \| STOP button: (pressed|released) \| Last stop: .*",
            line,
        )
        report = re.fullmatch(r"PIT (\d{1,10}) ([01]) ([01]) ([01])", line)
        if report:
            seq, full, relay, stop = map(int, report.groups())
            if seq <= c.seq.get(name, 0):
                return False
            c.board = "ESP32-C6"
            c.level = "full" if full else "ok"
            c.pump = "on" if relay else "off"
            c.stop = bool(stop)
        elif node:
            c.board, c.level, c.pump, c.stop = "NodeMCU", node[1], node[2], None
        elif esp:
            c.board, c.pump = "ESP32-C6", esp[1].lower()
            c.level = "full" if esp[2] == "FULL" else "ok"
            c.stop = esp[3] == "pressed"
        else:
            return False
        detail = f"level {c.level}, relay {c.pump}"
        if seq is not None:
            detail = f"#{seq} " + detail
        if c.stop is not None:
            detail += ", stop " + ("pressed" if c.stop else "released")
    else:
        return False
    if seq is not None:
        c.seq[name] = seq
    c.at[name] = time.time()
    c.seen[name] = time.monotonic()
    c.signal(name, "RX", f"{port} · {detail}")
    return True


class Monitor:
    def __init__(self, center, lock, configured=None):
        self.c, self.lock = center, lock
        self.configured = configured or {}
        self.devices = {}
        self.assignments = {}
        self.opened = {}
        self.retry = {}
        self.error = "Scanning USB ports"

    def assign(self, port, station):
        with self.lock:
            if (
                not self.c.disconnected
                or not isinstance(port, str)
                or port not in self.devices
            ):
                return False
            if not isinstance(station, str) or station not in (*BAUD, "Ignore", "Auto"):
                return False
            if station == "Auto":
                self.assignments.pop(port, None)
            else:
                self.assignments[port] = station
            return True

    def scan(self, ports):
        found = {p.device: p for p in ports if p.vid is not None}
        with self.lock:
            for port, old in self.devices.items():
                p = found.get(port)
                if not p or old["identity"] != (
                    p.vid,
                    p.pid,
                    p.serial_number,
                    p.location,
                ):
                    self.assignments.pop(port, None)
                    self.retry.pop(port, None)
            self.devices = {}
            for port, p in sorted(found.items()):
                station = self.assignments.get(port, identify(p))
                if not self.c.disconnected:
                    station = next(
                        (
                            k
                            for k, v in self.configured.items()
                            if v and v.lower() == port.lower()
                        ),
                        "",
                    )
                self.devices[port] = {
                    "port": port,
                    "station": station,
                    "description": p.description or "USB serial",
                    "assignment": self.assignments.get(port, "Auto"),
                    "identity": (p.vid, p.pid, p.serial_number, p.location),
                }
            counts = Counter(d["station"] for d in self.devices.values())
            for d in self.devices.values():
                name = d["station"]
                d["status"] = (
                    "Ignored"
                    if name == "Ignore"
                    else "Unassigned"
                    if not name
                    else "Ambiguous"
                    if counts[name] > 1
                    else "Listening"
                    if self.c.disconnected
                    else "Configured"
                )
            self.error = ""

    def snapshot(self):
        result = []
        for d in self.devices.values():
            row = {k: v for k, v in d.items() if k != "identity"}
            if row["status"] in ("Listening", "Configured"):
                if self.c.fresh(row["station"]):
                    row["status"] = "Receiving"
                elif row["port"] in self.retry:
                    row["status"] = "Busy or unavailable"
                elif (
                    d["identity"][:2] == (0x303A, 0x1001)
                    and row["assignment"] == "Auto"
                ):
                    row["status"] = "ESP candidate"
            result.append(row)
        return result

    def close(self, port):
        usb, name, _, _ = self.opened.pop(port)
        with self.lock:
            for values in (self.c.seen, self.c.seq, self.c.at):
                values.pop(name, None)
            if name == "Pit":
                self.c.board = "Pit node"
        try:
            usb.close()
        except OSError:
            pass

    def listen(self, factory):
        wanted = {
            p: (d["station"], d["identity"])
            for p, d in self.devices.items()
            if d["status"] == "Listening"
        }
        for port, (_, name, identity, _) in list(self.opened.items()):
            if wanted.get(port) != (name, identity):
                self.close(port)
        for port, (name, identity) in wanted.items():
            if time.monotonic() < self.retry.get(port, 0):
                continue
            try:
                if port not in self.opened:
                    usb = factory(port=None, baudrate=BAUD[name], timeout=0)
                    usb.dtr = usb.rts = False
                    usb.port = port
                    usb.open()
                    self.opened[port] = (usb, name, identity, bytearray())
                    self.retry.pop(port, None)
                usb, _, _, buf = self.opened[port]
                buf.extend(usb.read(2048))
                while b"\n" in buf:
                    line, _, tail = buf.partition(b"\n")
                    buf[:] = tail
                    if len(line) <= 180 and line.isascii():
                        with self.lock:
                            receive(self.c, name, line.decode().strip(), port)
                if len(buf) > 180:
                    buf.clear()
            except (OSError, ValueError):
                if port in self.opened:
                    self.close(port)
                self.retry[port] = time.monotonic() + 5

    def run(self):
        try:
            import serial
            from serial.tools import list_ports
        except ImportError:
            self.error = "Install pyserial to detect USB boards"
            return
        next_scan = 0
        while True:
            if time.monotonic() >= next_scan:
                try:
                    self.scan(list_ports.comports())
                except (OSError, ValueError):
                    self.scan([])
                    self.error = "USB scan unavailable"
                next_scan = time.monotonic() + 2
            if self.c.disconnected:
                self.listen(serial.Serial)
            time.sleep(0.05 if self.opened else 0.25)
