"""Read-only inspection. Never open the modem or issue hardware commands here."""

import json
import shutil
import time
from pathlib import Path


def metrics(root):
    result = {}
    try:
        ticks = list(
            map(int, Path("/proc/stat").read_text().splitlines()[0].split()[1:9])
        )
        total, idle = sum(ticks), sum(ticks[3:5])
        prev, wait = getattr(metrics, "last", (total, idle))
        if total > prev:
            result["CPU"] = round(100 * (1 - (idle - wait) / (total - prev)), 1)
        metrics.last = total, idle
        mem = {
            s.split(":")[0]: int(s.split()[1])
            for s in Path("/proc/meminfo").read_text().splitlines()
        }
        result["RAM"] = round(100 * (1 - mem["MemAvailable"] / mem["MemTotal"]), 1)
        result["Uptime"] = int(float(Path("/proc/uptime").read_text().split()[0]))
        result["Temperature"] = (
            int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000
        )
    except (OSError, IndexError, ValueError, KeyError, ZeroDivisionError):
        pass
    disk = shutil.disk_usage(root)
    result["Storage"] = round(100 * disk.used / disk.total, 1)
    return result


def inspect(c, sample=False):
    now = time.time()
    parts = []

    def add(name, status="Unknown", detail="No feedback sensor", source=None):
        at = c.at.get(source) if source else now if status != "Unknown" else None
        if source and not c.fresh(source):
            status, detail = "Offline", "No current frames"
        parts.append({"name": name, "status": status, "detail": detail[:160], "at": at})

    if c.disconnected:
        add("Safety interlock", detail="Read-only USB monitoring")
    else:
        add("Safety interlock", "Fault" if c.fault else "Healthy", c.fault or "Ready")
    add(
        "laptop",
        "Unknown" if c.practice else "Healthy",
        "Practice host · host metrics below"
        if c.practice
        else "Hub service responding",
    )
    if sample or not hasattr(c, "metrics"):
        c.metrics = metrics(c.root)
        c.measured = now
    for key, unit in zip(
        ("CPU", "RAM", "Storage", "Temperature", "Uptime"), ("%", "%", "%", " °C", " s")
    ):
        value = c.metrics.get(key)
        if value is None:
            add(key, detail="Metric unavailable")
        else:
            high = (unit == "%" and value >= 90) or (
                key == "Temperature" and value >= 80
            )
            add(key, "Warning" if high else "Healthy", f"{value}{unit}")
            parts[-1]["at"] = c.measured
    for key, name in [
        ("Pit", c.board),
        ("Mega", "Arduino Mega"),
        ("Uno", "Arduino Uno"),
    ]:
        add(name, "Healthy", "Current report" if c.fresh(key) else "No current frames", key)
    add(
        "Level probe",
        "Warning",
        f"{c.level or 'No reading'} · open wire indistinguishable from dry",
        "Pit",
    )
    add(
        "Tactile STOP",
        "Fault" if c.stop else "Healthy" if c.board == "ESP32-C6" else "Unknown",
        "Pressed" if c.stop else "Released" if c.board == "ESP32-C6" else "No input",
        "Pit",
    )
    add(
        "Relay output",
        "Healthy" if c.disconnected or (c.pump == "on") == c.run else "Warning",
        f"Reported {c.pump or '—'} · contacts unverified",
        "Pit",
    )
    add(
        "Feed pump", detail="No flow feedback" if c.disconnected else "No flow feedback · request " + ("run" if c.run else "stop")
    )
    add("Check valve")
    add(
        "HX711",
        "Healthy" if c.raw is not None else "Fault",
        f"Raw counts · {c.raw}",
        "Mega",
    )
    add("Load cell", detail="Uncalibrated · bridge integrity unverified")
    add(
        "E-stop sense",
        "Fault" if c.estop else "Healthy",
        "Open" if c.estop else "Closed",
        "Mega",
    )
    add("Power cutoff", detail="Mechanical isolation requires physical inspection")
    add("Reset button", detail="D4 · momentary input")
    add("Alarm LED")
    add(
        "Outlet controller",
        "Healthy" if c.disconnected or c.outlet == c.target else "Warning",
        f"Board report {c.outlet}" if c.disconnected else f"Command {c.target} · board {c.outlet or '—'}",
        "Uno",
    )
    add("Diverter servo", detail="No position encoder")
    add("Turbidity sensor", detail="Manual grading · no inline telemetry")
    add("Water recovery", detail="Awaiting calibrated measurements")
    if c.rows:
        row = c.rows[-1]
        add(
            "Manual reading",
            "Warning",
            f"{row['entered']} · grade {row['jar']} · {row['date']} {row['time']}",
        )
        parts[-1]["at"] = row["at"]
    else:
        add("Manual reading", detail="No grade requested")
    # Optional passive report from the modem owner. Never take its serial port.
    try:
        modem = json.loads((c.root / "modem.json").read_text())
        stamp = float(modem["at"])
        if not 0 < stamp <= now:
            raise ValueError()
    except (OSError, ValueError, KeyError, TypeError):
        modem, stamp = {}, None
    for key, name in (
        ("connected", "GSM modem"),
        ("registered", "Network registration"),
        ("signal", "Signal strength"),
        ("delivered", "SMS delivery"),
    ):
        value = modem.get(key)
        if key == "signal" and type(value) is int and 0 <= value <= 31:
            add(name, "Warning" if value == 0 else "Healthy", f"CSQ {value} / 31")
        elif key != "signal" and type(value) is bool:
            add(
                name,
                "Healthy" if value else "Warning",
                "Confirmed" if value else "Negative report",
            )
        else:
            add(name, detail="No modem report")
            continue
        parts[-1]["at"] = stamp
        if now - stamp >= 30:
            parts[-1]["status"] = "Offline"
    try:
        sync = json.loads((c.root / "sync.json").read_text())
        stale = not 0 <= now - sync["at"] < 30
        add(
            "CRM sync",
            "Offline"
            if stale
            else "Warning"
            if sync["error"] or not sync["last"]
            else "Healthy",
            f"{sync['pending']} pending · last sync {sync['last'] or 'never'}"
            + (" · connection error" if sync["error"] else ""),
        )
        parts[-1]["at"] = sync["at"]
        add(
            "SMS ledger",
            "Unknown" if not sync["live"] or not sync["sms"] else "Warning",
            ("Live · " if sync["live"] else "Dry run · ")
            + str(sync["sms"])
            + " · delivery unverified",
        )
    except (OSError, ValueError, KeyError, TypeError):
        add("CRM sync", detail="Agent report unavailable")
        add("SMS ledger", detail="Agent report unavailable")
    if sample:
        point = dict(at=now, raw=c.raw if c.fresh("Mega") else None, **c.metrics)
        c.samples.append(point)
        if c.disconnected:
            return parts
        for part in parts:
            key = part["name"]
            if c.previous.get(key) != part["status"]:
                c.record(key, part["status"])
                c.previous[key] = part["status"]
        if len(c.samples) == 1 or now - getattr(c, "saved", 0) >= 60:
            c.record("sample", json.dumps({"metrics": point, "parts": parts}))
            c.saved = now
    return parts
