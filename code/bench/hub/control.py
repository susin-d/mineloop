"""Bench interlocks. All transitions are serialized by the hub lock."""

import csv
import math
import sqlite3
import time
from collections import deque
from datetime import datetime
from pathlib import Path


class Center:
    def __init__(self, root, practice, limits, timeout=120, commissioned=False, *, disconnected=False):
        self.root = Path(root)
        self.disconnected = disconnected
        self.practice = practice
        self.limits = limits
        self.timeout = timeout
        self.commissioned = commissioned or practice
        self.fault = "" if practice else "Startup lock"
        self.ack = False
        self.reset_until = 0
        self.target = "C"
        self.outlet = None
        self.pending = None
        self.run = False
        self.started = self.changed = self.graded = 0
        self.pump = self.level = self.raw = self.estop = self.stop = None
        self.board = "Pit node"
        self.boot = None
        self.seq, self.seen, self.at = {}, {}, {}
        self.rows = deque(maxlen=300)
        self.samples = deque(maxlen=120)
        self.signals = deque(maxlen=160)
        self.inputs = {"full": False, "estop": False, "raw": None}
        self.events = deque(maxlen=60)
        self.previous = {}
        self.db = sqlite3.connect(":memory:" if disconnected else self.root / "history.sqlite", check_same_thread=False)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS history(at REAL, mode TEXT, action TEXT, detail TEXT)"
        )
        self.mode = "practice" if practice else "bench"
        self.events.extend(
            self.db.execute(
                "SELECT at,action,detail FROM history WHERE mode=? AND action!='sample' ORDER BY rowid DESC LIMIT 59",
                (self.mode,),
            )
        )
        if disconnected:
            self.fault = ""
            return
        self.record("Startup", self.fault or "Simulation")
        if practice:
            self.simulate()

    def record(self, action, detail):
        now = time.time()
        if action != "sample":
            self.events.appendleft((now, action, detail))
        with self.db:
            self.db.execute(
                "INSERT INTO history VALUES(?,?,?,?)", (now, self.mode, action, detail)
            )

    def log(self, name, columns, values):
        path = self.root / (name + "_log.csv")
        with path.open("a", newline="") as f:
            writer = csv.writer(f)
            if not f.tell():
                writer.writerow(columns.split())
            writer.writerow(values)

    def set_run(self, run, why):
        if run == self.run:
            return
        self.run = run
        if not run:
            self.issued = False
        self.changed = time.monotonic()
        if run:
            self.started = self.changed
        self.record("Pump request", why)
        self.log(
            "pit",
            "date time event level pump",
            [
                *datetime.now().strftime("%Y-%m-%d %H:%M:%S").split(),
                "run" if run else "stop: " + why,
                self.level,
                self.pump,
            ],
        )

    def trip(self, why):
        if self.target != "C":
            self.graded = time.monotonic()
        self.target = "C"
        if self.pending and self.pending["jar"] != "C":
            self.pending = None
        self.reset_until = 0
        new = self.fault != why
        self.fault = why
        self.set_run(False, why)
        if new:
            self.ack = False
            self.record("Fault", why)

    def fresh(self, name):
        return time.monotonic() - self.seen.get(name, -math.inf) < 3

    def check(self):
        for name in ("Mega", "Uno", "Pit"):
            if not self.fresh(name):
                return name + " telemetry missing"
        if self.estop is not False or self.stop:
            return "Stop input active"
        if self.raw is None:
            return "HX711 invalid"
        if self.level not in ("ok", "full"):
            return "Level invalid"
        now = time.monotonic()
        if self.run and now - self.started >= self.timeout:
            return "FILL TIMEOUT"
        if self.target != "C" and now - self.graded >= 30:
            return "Manual reading expired"
        if (self.outlet != self.target or self.pending) and now - self.graded >= 3:
            return "Outlet acknowledgement missing"
        if (self.pump == "on") != self.run and now - self.changed >= 3:
            return "Relay acknowledgement missing"
        return ""

    def guard(self):
        if self.disconnected:
            return
        reason = self.check()
        if reason:
            self.trip(reason)
        elif self.level == "full":
            self.set_run(False, "level full")

    def signal(self, station, direction, detail):
        self.signals.appendleft((time.time(), station, direction, detail))

    def frame(self, name, n):
        if name in self.seen and not self.fresh(name):
            self.trip(name + " telemetry missing")
        if n <= self.seq.get(name, 0):
            self.seen.pop(name, None)
            self.seq.pop(name, None)
            self.trip(name + " counter reset or frozen")
            return False
        self.seq[name] = n
        self.at[name] = time.time()
        self.seen[name] = time.monotonic()
        return True

    def pit(self, board, boot, n, full, running, stop):
        if self.boot != boot:
            if self.boot is not None:
                self.trip("Pit reboot")
            self.seq.pop("Pit", None)
            self.boot = boot
        if not self.frame("Pit", n):
            return
        self.board = board
        self.level = "full" if full else "ok"
        self.stop = bool(stop)
        if stop:
            self.trip("Pit STOP or timeout")
        pump = "on" if running else "off"
        if pump != self.pump:
            self.record("Relay report", pump)
        if self.run and not running and getattr(self, "issued", False) and not full:
            self.trip("Pump permit interrupted")
        self.signal("Pit", "RX", f"#{n} level {self.level}, relay {pump}, stop {stop}")
        self.pump = pump
        self.guard()
        self.issued = self.run

    def mega(self, n, raw, estop, reset):
        if not self.frame("Mega", n):
            return
        if estop not in (0, 1) or reset not in (0, 1):
            raise ValueError()
        self.signal("Mega", "RX", f"#{n} raw {raw}, stop {estop}, reset {reset}")
        self.estop = bool(estop)
        self.raw = raw if -8388608 < raw < 8388607 else None
        if self.estop or self.raw is None:
            self.trip("Stop input active" if self.estop else "HX711 invalid")
        elif reset and time.monotonic() < self.reset_until:
            self.reset()

    def uno(self, line):
        if line.startswith("LINK "):
            _, seq, grade = line.split()
            if not self.frame("Uno", int(seq)):
                return
        elif line.startswith("OUTLET "):
            grade = line.split()[1]
        else:
            self.trip("Uno restart or invalid frame")
            return
        if grade not in ("A", "B", "C"):
            raise ValueError()
        if grade != self.outlet or self.pending:
            self.record("Uno report", grade)
        self.signal("Uno", "RX", line)
        self.outlet = grade
        if self.pending and grade == self.target:
            self.pending["confirmed"] = True
            self.pending = None

    def simulate(self):
        n = max(self.seq.values(), default=0) + 1
        raw = self.inputs["raw"]
        self.signal("Mega", "TX", "H")
        self.signal("Uno", "TX", self.target + "H")
        self.mega(n, round(2400 + 100 * math.sin(n / 12)) if raw is None else raw,
                  int(self.inputs["estop"]), 0)
        self.uno(f"LINK {n} {self.target}")
        self.pit("ESP32-C6", "simulation", n, self.inputs["full"], self.run, False)
        self.signal("Pit", "TX", "run" if self.run else "stop")

    def reset(self):
        if (
            self.check()
            or self.pump != "off"
            or self.outlet != "C"
            or not self.commissioned
        ):
            raise ValueError("Reset blocked until safety checks pass")
        self.fault = ""
        self.reset_until = 0
        self.ack = False
        self.record("Reset", "Local operator · idle")

    def command(self, action, body):
        if self.disconnected:
            raise ValueError("Hardware disconnected")
        self.guard()
        if action == "simulate" and self.practice:
            name, value = body.get("name"), body.get("value")
            if name == "raw":
                if value is not None and (type(value) is not int or not -8388608 <= value <= 8388607):
                    raise ValueError("Enter a signed 24-bit count")
            elif name not in ("full", "estop") or type(value) is not bool:
                raise ValueError("Invalid practice input")
            self.inputs[name] = value
            self.simulate()
            self.record("Practice input", f"{name} = {value}")
        elif action == "stop":
            self.trip("Operator safe stop")
        elif action == "pit/stop":
            self.set_run(False, "operator")
        elif action == "ack":
            self.ack = True
        elif action == "reset":
            if self.practice:
                self.reset()
            elif self.commissioned and not self.check():
                self.reset_until = time.monotonic() + 15
            else:
                raise ValueError("Check interlocks and commissioning")
        elif action == "diagnose":
            self.record("Diagnostics", self.check() or "Current safety frames valid")
        elif action == "clear":
            self.rows.clear()
        elif action == "safe":
            self.grade("C", "C (safe button)", "")
        elif self.fault or not self.commissioned:
            raise ValueError("Controls locked")
        elif action == "pit/run":
            if self.level != "ok" or self.pump != "off" or self.run:
                raise ValueError("Check level and relay")
            self.issued = False
            self.set_run(True, "operator")
        elif action == "grade":
            entry = str(body.get("ntu", "")).strip()
            batch = str(body.get("batch", "")).strip()
            if (
                len(batch) > 40
                or batch.startswith(("=", "+", "-", "@"))
                or not batch.isprintable()
            ):
                raise ValueError("Invalid batch")
            try:
                value = float(entry)
                if not math.isfinite(value) or value < 0 or len(entry) > 20:
                    raise ValueError()
            except ValueError:
                self.trip("Invalid manual reading")
                if entry.lower() == "x":
                    self.grade("C", "x", batch)
                    return
                raise ValueError("Enter a nonnegative reading")
            a, b = self.limits
            self.grade("A" if value < a else "B" if value <= b else "C", entry, batch)
        else:
            raise ValueError("Unknown action")
        self.record("Operator", action)

    def grade(self, grade, entry, batch):
        if grade != "C" and self.pending:
            raise ValueError("Awaiting previous grade acknowledgement")
        self.target = grade
        self.graded = time.monotonic()
        date, clock = datetime.now().strftime("%Y-%m-%d %H:%M:%S").split()
        no = self.rows[-1]["no"] + 1 if self.rows else 1
        self.pending = {
            "at": time.time(),
            "no": no,
            "date": date,
            "time": clock,
            "batch": batch,
            "entered": entry,
            "jar": grade,
            "confirmed": False,
        }
        self.rows.append(self.pending)
        self.log(
            "grading",
            "no date time batch entered jar uno_confirmed mode",
            [no, date, clock, batch, entry, grade, "sent", self.mode + " manual"],
        )
        self.record("Outlet request", grade)
