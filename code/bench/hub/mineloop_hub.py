"""MineLoop local control center. See code/bench/README.md for commissioning."""

import argparse
import csv
import hashlib
import hmac
import io
import ipaddress
import json
import math
import os
import re
import secrets
import sqlite3
import threading
import time
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from control import Center
from firmware import Builds, TARGETS
from flask import render_template
from flask import Flask, abort, jsonify, request, send_file, session
from health import inspect
from werkzeug.serving import make_server

ROOT = Path(__file__).resolve().parent
app = Flask(__name__, static_folder="ui", template_folder="pages")
builds = Builds(ROOT / "practice/builds")
pages = {"": "Overview", "pit": "Pit", "mega": "Station 1", "uno": "Station 2",
         "signals": "Signals", "firmware": "Firmware", "health": "Health", "activity": "Activity"}
app.config.update(
    SECRET_KEY=secrets.token_hex(32),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Strict",
    PERMANENT_SESSION_LIFETIME=1800,
    MAX_CONTENT_LENGTH=4096,
)
node = Flask("pit", static_folder=None)
node.config["MAX_CONTENT_LENGTH"] = 256
lock = threading.RLock()
failures = {}
sessions = set()
center = None
lan = None
password = key = b""


def local():
    addr = ipaddress.ip_address(request.remote_addr)
    if addr.is_loopback:
        return True
    if not lan or addr not in lan.network:
        abort(403)
    return False


@app.before_request
def protect():
    loop = local()
    if loop and request.host.split(":")[0] not in ("localhost", "127.0.0.1"):
        abort(403)
    if not loop and (
        not request.is_secure or request.host.split(":")[0] != str(lan.ip)
    ):
        abort(403)
    if request.method == "POST":
        if not request.is_json or request.headers.get("X-Control") != "local":
            abort(403)
        if (
            request.headers.get("Origin", request.host_url[:-1])
            != request.host_url[:-1]
        ):
            abort(403)
        if not isinstance(request.get_json(silent=True), dict):
            abort(400)
    if request.endpoint in ("page", "static", "login") or (loop and request.path in ("/state", "/api/signals")):
        return
    if center.disconnected:
        if loop and request.endpoint in ("firmware", "package"):
            return
        abort(403)
    if loop and center.practice and request.path != "/logout":
        return
    if not session.get("operator") or session["operator"] not in sessions:
        abort(401)


@app.after_request
def headers(response):
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Frame-Options": "DENY",
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
        }
    )
    return response


@app.get("/", defaults={"slug": ""})
@app.get("/<slug>")
def page(slug):
    if center.practice:
        abort(404)
    if slug not in pages:
        abort(404)
    return render_template("shell.html", slug=slug, pages=pages, targets=TARGETS)


@app.get("/api/signals")
def signals():
    with lock:
        return jsonify(list(center.signals))


@app.route("/api/builds", methods=["GET", "POST"])
def firmware():
    if not local() or not (center.disconnected or center.practice):
        abort(403)
    if request.method == "POST":
        name = request.json.get("target")
        if not isinstance(name, str) or name not in TARGETS:
            abort(400)
        if not builds.start(name):
            return jsonify(msg="Another compile is in progress"), 409
        return jsonify(ok=True), 202
    return jsonify({name: builds.status(name) for name in TARGETS})


@app.get("/api/package/<target>")
def package(target):
    if not local() or not (center.disconnected or center.practice) or target not in TARGETS:
        abort(403)
    if builds.status(target)["status"] != "Passed":
        abort(409)
    return send_file(builds.output / (target + ".zip"), as_attachment=True)


@app.post("/login")
def login():
    addr = request.remote_addr
    now = time.monotonic()
    with lock:
        attempts = failures[addr] = [t for t in failures.get(addr, []) if now - t < 60]
        if len(attempts) >= 5:
            abort(429)
        if not password or not secrets.compare_digest(
            str(request.json.get("password")).encode(), password
        ):
            attempts.append(now)
            abort(401)
        failures.pop(addr, None)
        session.clear()
        session.permanent = True
        session["operator"] = secrets.token_hex(24)
        sessions.add(session["operator"])
        center.record("Operator", "Signed in")
    return jsonify(ok=True)


@app.post("/logout")
def logout():
    sessions.discard(session["operator"])
    session.clear()
    return jsonify(ok=True)


@app.get("/state")
def snapshot():
    with lock:
        c = center
        c.guard()
        return jsonify(
            at=time.time(),
            practice=c.practice,
            disconnected=c.disconnected,
            canControl=(local() and c.practice) or session.get("operator") in sessions,
            components=inspect(c),
            fault=c.fault,
            ack=c.ack,
            resetPending=time.monotonic() < c.reset_until,
            commissioned=c.commissioned,
            outlet=c.outlet if c.fresh("Uno") else None,
            target=None if c.disconnected else c.target,
            link=c.fresh("Uno"),
            msg=c.fault,
            rows=list(c.rows),
            limit_a=c.limits[0],
            limit_b=c.limits[1],
            samples=list(c.samples),
            events=list(c.events),
            frames=c.seq.copy(),
            reported=c.at.copy(),
            inputs=c.inputs if c.practice else None,
            mega={"link": c.fresh("Mega"), "raw": c.raw if c.fresh("Mega") else None, "estop": c.estop if c.fresh("Mega") else None},
            pit={
                "board": c.board,
                "link": c.fresh("Pit"),
                "level": c.level if c.fresh("Pit") else None,
                "pump": c.pump if c.fresh("Pit") else None,
                "cmd": None if c.disconnected else "run" if c.run else "stop",
                "msg": c.fault,
            },
        )


@app.post("/<path:action>")
def command(action):
    if action not in {
        "grade",
        "simulate",
        "safe",
        "pit/run",
        "pit/stop",
        "stop",
        "reset",
        "ack",
        "diagnose",
        "clear",
    }:
        abort(404)
    with lock:
        try:
            center.command(action, request.json)
            if action == "diagnose":
                inspect(center, True)
        except (OSError, sqlite3.Error):
            center.trip("Storage unavailable")
            abort(503)
        except ValueError as exc:
            center.record("Rejected", str(exc))
            return jsonify(ok=False, msg=str(exc)), 409
        return jsonify(ok=True, jar=center.target)


@app.get("/log.csv")
def grades():
    file = center.root / "grading_log.csv"
    if not file.exists():
        abort(404)
    return send_file(file, as_attachment=True)


@app.get("/history.csv")
def export():
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["unix_time", "mode", "action", "detail"])
    with lock:
        rows = center.db.execute(
            "SELECT * FROM history ORDER BY rowid DESC LIMIT 10000"
        ).fetchall()
    writer.writerows(rows)
    return app.response_class(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=history.csv"},
    )


def sign(data):
    return hmac.new(key, data, hashlib.sha256).hexdigest()


@node.post("/node/pit")
def poll():
    local()
    data = request.get_data()
    if (
        center.practice
        or len(key) < 32
        or not hmac.compare_digest(sign(data), request.headers.get("X-Signature", ""))
    ):
        abort(403)
    with lock:
        if not re.fullmatch(
            rb"(NodeMCU|ESP32-C6),[0-9a-f]{1,16},[0-9]{1,10},[01],[01],[01]", data
        ):
            center.trip("Invalid pit frame")
            abort(400)
        board, boot, *fields = data.decode().split(",")
        center.pit(board, boot, *map(int, fields))
        reply = "run" if center.run and not center.fault else "stop"
        center.signal("Pit", "TX", reply)
        return sign(data + b"," + reply.encode())


def serial_worker(name, port):
    import serial

    while True:
        try:
            with serial.Serial(
                port, 9600 if name == "Uno" else 115200, timeout=0.1, write_timeout=0.2
            ) as usb:
                next_send = 0
                previous = None
                while True:
                    line = usb.readline(100).decode().strip()
                    with lock:
                        if line:
                            if name == "Uno":
                                center.uno(line)
                            else:
                                center.mega(*map(int, line.split(",")))
                        center.guard()
                        now = time.monotonic()
                        if now >= next_send or previous != center.target:
                            previous = center.target
                            usb.write(
                                (previous + "H" if name == "Uno" else "H").encode()
                            )
                            center.signal(name, "TX", previous + "H" if name == "Uno" else "H")
                            next_send = now + 1
        except Exception:  # noqa: BLE001 - drop link and retry even for driver-specific errors
            with lock:
                center.seen.pop(name, None)
                center.trip(name + " serial fault")
            time.sleep(2)


def watch():
    next_sample = 0
    while True:
        with lock:
            try:
                if center.practice:
                    center.simulate()
                center.guard()
                if time.monotonic() >= next_sample:
                    inspect(center, True)
                    next_sample = time.monotonic() + 2
            except Exception:
                center.trip("Local diagnostic or storage error")
                app.logger.exception("Watchdog fault")
        time.sleep(0.2)


def load_limits():
    """Grade limits are bench working values kept OUT of the repository (AGENTS.md, D-16).
    Set them in environment variables MINELOOP_GRADE_A_BELOW / MINELOOP_GRADE_B_UP_TO,
    or in grade_limits.json next to this file (copy grade_limits.example.json)."""
    a, b = (
        os.environ.get("MINELOOP_GRADE_A_BELOW"),
        os.environ.get("MINELOOP_GRADE_B_UP_TO"),
    )
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "grade_limits.json")
    if (a is None or b is None) and os.path.exists(path):
        with open(path) as f:
            cfg = json.load(f)
        a = a if a is not None else cfg.get("grade_a_below")
        b = b if b is not None else cfg.get("grade_b_up_to")
    try:
        a, b = float(a), float(b)
    except (TypeError, ValueError):
        raise SystemExit(
            "Grade limits not set. Copy grade_limits.example.json to grade_limits.json "
            "and fill in the bench working values (see code/bench/README.md)."
        )
    if not 0 < a < b or not math.isfinite(b):
        raise SystemExit("Grade limits must satisfy 0 < grade_a_below < grade_b_up_to.")
    return a, b


UNO_IDS = {(0x2341, 0x0001), (0x2341, 0x0043), (0x2341, 0x0243), (0x2A03, 0x0043)}
MEGA_IDS = {(0x2341, 0x0010), (0x2341, 0x0042), (0x2341, 0x0242), (0x2A03, 0x0010), (0x2A03, 0x0042)}


def pick_uno(ports):
    """The Uno's port name, or None if no candidate is connected.

    The Mega and the GSM modem's USB-serial adapter share the laptop's USB ports with
    the Uno, so the hub never guesses: if it cannot tell them apart it stops and asks."""
    usb = [p for p in ports if p.vid is not None]      # skips built-in and Bluetooth ports
    unos = [p for p in usb if (p.vid, p.pid) in UNO_IDS]
    found = unos or [p for p in usb if (p.vid, p.pid) not in MEGA_IDS]
    if len(found) > 1:
        names = "\n".join(f"  {p.device}  {p.description}" for p in found)
        raise SystemExit("More than one USB board could be the Uno:\n" + names +
                         "\nUnplug the Uno to see which name disappears, plug it back in, "
                         "then start the hub with --port <name>.")
    return found[0].device if found else None


def find_port():
    from serial.tools import list_ports
    return pick_uno(list_ports.comports())


def main():
    global center, password, key, lan
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default=os.getenv("UNO_PORT"))
    parser.add_argument("--mega", default=os.getenv("MEGA_PORT"))
    parser.add_argument("--no-uno", action="store_true")
    parser.add_argument("--web-port", type=int, default=5000)
    parser.add_argument("--pump-max-run", type=int, default=120)
    parser.add_argument("--test-simulator", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    practice = args.test_simulator
    if practice and args.port != "none":
        parser.error("Test simulator requires --port none")
    if args.port == "none" and not practice:
        password = key = b""
        lan = None
        center = Center(ROOT, False, (None, None), disconnected=True)
        server = make_server("127.0.0.1", args.web_port, app, threaded=True)
        threading.Thread(target=watch, daemon=True).start()
        print(f"Disconnected console http://127.0.0.1:{args.web_port}", flush=True)
        server.serve_forever()
        return
    password = os.getenv("MINELOOP_OPERATOR_PASSWORD", "").encode()
    key = os.getenv("PIT_KEY", "").encode()
    if (not practice and len(password) < 12) or args.pump_max_run <= 0:
        parser.error(
            "Set MINELOOP_OPERATOR_PASSWORD (12+ characters) and a positive timeout"
        )
    root = ROOT / "practice" if practice else ROOT
    root.mkdir(exist_ok=True)
    if not practice and os.getenv("HUB_LAN"):
        lan = ipaddress.ip_interface(os.environ["HUB_LAN"])
        if not isinstance(lan, ipaddress.IPv4Interface) or not any(
            lan.network.subnet_of(ipaddress.ip_network(n))
            for n in ("192.168.0.0/16", "172.16.0.0/12", "10.0.0.0/8")
        ):
            parser.error("HUB_LAN must be a private IPv4 interface with prefix")
        app.config["SESSION_COOKIE_SECURE"] = True
    if not practice and not args.no_uno and not args.port:
        args.port = find_port()
    if not practice and not args.no_uno and args.port and args.mega and args.port.casefold() == args.mega.casefold():
        parser.error("Use distinct serial devices")
    ready = bool(
        lan
        and args.port
        and args.mega
        and not args.no_uno
        and len(key) >= 32
        and os.getenv("CUTOFF_VERIFIED") == "yes"
    )
    if practice:
        print("Using synthetic practice limits only. No site calibration loaded.")
        limits = (1.0, 2.0)
    else:
        limits = load_limits()
    center = Center(root, practice, limits, args.pump_max_run, ready)
    servers = [make_server("127.0.0.1", args.web_port, app, threaded=True)]
    if lan:
        servers.append(
            make_server(
                str(lan.ip),
                args.web_port,
                app,
                threaded=True,
                ssl_context=(os.environ["HUB_CERT"], os.environ["HUB_TLS_KEY"]),
            )
        )
        if not practice:
            servers.append(make_server(str(lan.ip), 5001, node, threaded=True))
    if not practice:
        for name, port in (
            ("Uno", None if args.no_uno else args.port),
            ("Mega", args.mega),
        ):
            if port:
                threading.Thread(
                    target=serial_worker, args=(name, port), daemon=True
                ).start()
    threading.Thread(target=watch, daemon=True).start()
    for server in servers[1:]:
        threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"Local console http://127.0.0.1:{args.web_port}", flush=True)
    servers[0].serve_forever()


if __name__ == "__main__":
    main()
