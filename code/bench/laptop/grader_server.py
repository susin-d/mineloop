#!/usr/bin/env python3
"""
MineLoop - manual water grading from a web page (Station 2, manual mode).

The operator reads the lab nephelometer, types the NTU on the page, and the
Uno swings the outlet tube to jar A, B or C. Superseded by code/bench/pi_hub/mineloop_hub.py;
kept for laptop-only use. Grade limits come from grade_limits.json (not in the repo).
Every entry is logged to grading_log.csv with the time.

Run on the Raspberry Pi (Uno on a USB port) or on a laptop (Uno on USB):
    pip install flask pyserial
    python3 grader_server.py                 # finds the Uno by itself
    python3 grader_server.py --port COM5     # Windows, if auto-find fails
    python3 grader_server.py --port none     # practice run with no Uno
Then open  http://<pi-ip>:5000  (or http://localhost:5000 on the laptop).
"""
import argparse
import csv
import json
import glob
import os
import threading
import time
from datetime import datetime

from flask import Flask, jsonify, request

LIMIT_A = None  # set in main() from load_limits()
LIMIT_B = None
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "grading_log.csv")

app = Flask(__name__)
lock = threading.Lock()
state = {"outlet": "C", "link": False, "last_msg": "", "entries": []}
link = None  # serial port, or FakeUno for a practice run


def load_limits():
    """Grade limits are bench working values kept OUT of the repository (AGENTS.md, D-16).
    Set them in environment variables MINELOOP_GRADE_A_BELOW / MINELOOP_GRADE_B_UP_TO,
    or in grade_limits.json next to this file (copy grade_limits.example.json)."""
    a, b = os.environ.get("MINELOOP_GRADE_A_BELOW"), os.environ.get("MINELOOP_GRADE_B_UP_TO")
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "grade_limits.json")
    if (a is None or b is None) and os.path.exists(path):
        with open(path) as f:
            cfg = json.load(f)
        a = a if a is not None else cfg.get("grade_a_below")
        b = b if b is not None else cfg.get("grade_b_up_to")
    try:
        a, b = float(a), float(b)
    except (TypeError, ValueError):
        raise SystemExit("Grade limits not set. Copy grade_limits.example.json to grade_limits.json "
                         "and fill in the bench working values (see code/bench/README.md).")
    if not 0 < a < b:
        raise SystemExit("Grade limits must satisfy 0 < grade_a_below < grade_b_up_to.")
    return a, b


class FakeUno:
    """Stands in for the Uno during a practice run (--port none)."""
    def __init__(self):
        self.buf = []

    def write(self, data):
        for ch in data.decode():
            if ch in "ABC":
                self.buf.append(f"OUTLET {ch}")
            elif ch == "H" and not state["link"]:
                self.buf.append("LINK OK")

    def readline(self):
        time.sleep(0.05)
        return (self.buf.pop(0) + "\n").encode() if self.buf else b""


def find_port():
    ports = sorted(glob.glob("/dev/ttyACM*") + glob.glob("/dev/ttyUSB*"))
    if ports:
        return ports[0]
    try:  # Windows / macOS
        from serial.tools import list_ports
        for p in list_ports.comports():
            if "Arduino" in (p.description or "") or "CH340" in (p.description or ""):
                return p.device
        ports = [p.device for p in list_ports.comports()]
        return ports[0] if ports else None
    except Exception:
        return None


def grade_for(ntu):
    if ntu < LIMIT_A:
        return "A"
    if ntu <= LIMIT_B:
        return "B"
    return "C"


def send(cmd):
    with lock:
        link.write(cmd.encode())


def heartbeat():
    while True:
        try:
            send("H")
        except Exception as e:
            state["link"] = False
            state["last_msg"] = f"serial error: {e}"
        time.sleep(1)


def reader():
    while True:
        try:
            line = link.readline().decode(errors="ignore").strip()
        except Exception:
            time.sleep(0.5)
            continue
        if not line:
            continue
        state["last_msg"] = line
        if line.startswith("OUTLET "):
            state["outlet"] = line.split()[1]
        elif line == "LINK OK":
            state["link"] = True
        elif line.startswith("FAULT"):
            state["link"] = False


def log_entry(entered, ntu, grade):
    new = not os.path.exists(LOG_FILE)
    with open(LOG_FILE, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "entered", "ntu", "grade_sent", "mode"])
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), entered,
                    "" if ntu is None else ntu, grade, "manual (lab nephelometer)"])


@app.post("/grade")
def grade_route():
    entered = (request.json or {}).get("ntu", "").strip().lower()
    ntu = None
    try:
        if entered in ("", "x", "over"):
            grade = "C"          # over-range or blank -> safe side
        else:
            ntu = float(entered)
            if ntu < 0:
                raise ValueError
            grade = grade_for(ntu)
    except ValueError:
        grade = "C"              # anything unreadable -> safe side
    send(grade)
    log_entry(entered, ntu, grade)
    t = datetime.now().strftime("%H:%M:%S")
    state["entries"] = ([{"t": t, "entered": entered or "(blank)", "grade": grade}] + state["entries"])[:12]
    return jsonify(ok=True, grade=grade)


@app.post("/safe")
def safe_route():
    send("C")
    log_entry("SAFE button", None, "C")
    state["entries"] = ([{"t": datetime.now().strftime("%H:%M:%S"), "entered": "SAFE", "grade": "C"}] + state["entries"])[:12]
    return jsonify(ok=True)


@app.get("/state")
def state_route():
    return jsonify(outlet=state["outlet"], link=state["link"], msg=state["last_msg"], entries=state["entries"],
                   limit_a=LIMIT_A, limit_b=LIMIT_B)


@app.get("/")
def page():
    return PAGE


PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>MineLoop grading</title>
<style>
body{margin:0;background:#0e1b21;color:#e8eef0;font:17px/1.4 system-ui,Segoe UI,Roboto,sans-serif}
main{max-width:900px;margin:0 auto;padding:22px}
h1{font-size:26px;margin:0 0 4px}.mode{display:inline-block;background:#5a3b00;color:#ffd894;padding:6px 12px;border-radius:6px;font-weight:700;margin:8px 0 18px}
.row{display:flex;gap:12px;flex-wrap:wrap;align-items:center}
input{font-size:32px;width:180px;padding:10px;border-radius:10px;border:2px solid #2c4650;background:#081116;color:#fff}
button{font-size:20px;padding:14px 22px;border:0;border-radius:10px;background:#ff6b1a;color:#fff;font-weight:700;cursor:pointer}
button.safe{background:#33404a}
.jars{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin:24px 0}
.jar{border:3px solid #2c4650;border-radius:14px;padding:18px;text-align:center;opacity:.45}
.jar b{display:block;font-size:46px}.jar.on{opacity:1}
#A.on{border-color:#2ec4b6;background:#2ec4b61f}#B.on{border-color:#ffb000;background:#ffb0001f}#C.on{border-color:#ff5a36;background:#ff5a361f}
.small{color:#8fa7af;font-size:14px}table{width:100%;border-collapse:collapse;font-size:15px}td,th{padding:6px;border-bottom:1px solid #2c4650;text-align:left}
.bad{color:#ff6b6b}.good{color:#7be0b0}
</style></head><body><main>
<h1>MineLoop · Station 2 water grading</h1>
<div class="mode">MANUAL GRADING – operator reads the lab nephelometer</div>
<form id="f" class="row" autocomplete="off">
  <input id="ntu" inputmode="decimal" placeholder="NTU" autofocus>
  <button>Route water</button>
  <button type="button" class="safe" onclick="safe()">Send to C now</button>
</form>
<p class="small">Type the meter reading and press Enter. Over-range (display shows 1)? Type x → jar C.</p>
<div class="jars">
  <div class="jar" id="A"><b>A</b><span id="tA">below A limit</span><br><span class="small">reuse for washing</span></div>
  <div class="jar" id="B"><b>B</b><span id="tB">up to B limit</span><br><span class="small">dust control, curing</span></div>
  <div class="jar" id="C"><b>C</b><span id="tC">above B limit</span><br><span class="small">back to the bag</span></div>
</div>
<p>Link to Uno: <span id="link">…</span></p>
<table><thead><tr><th>Time</th><th>Entered</th><th>Sent to</th></tr></thead><tbody id="log"></tbody></table>
</main><script>
const $=id=>document.getElementById(id);
function esc(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
$('f').onsubmit=e=>{e.preventDefault();fetch('/grade',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ntu:$('ntu').value})}).then(()=>{$('ntu').value='';$('ntu').focus();poll()})};
function safe(){fetch('/safe',{method:'POST'}).then(poll)}
function poll(){fetch('/state').then(r=>r.json()).then(d=>{
 $('tA').textContent='below '+d.limit_a+' NTU';$('tB').textContent=d.limit_a+' – '+d.limit_b+' NTU';$('tC').textContent='above '+d.limit_b+' NTU';
 ['A','B','C'].forEach(j=>$(j).classList.toggle('on',d.outlet===j));
 $('link').textContent=d.link?'connected':'NOT connected – outlet held at C';$('link').className=d.link?'good':'bad';
 $('log').innerHTML=d.entries.map(e=>'<tr><td>'+esc(e.t)+'</td><td>'+esc(e.entered)+'</td><td>Jar '+esc(e.grade)+'</td></tr>').join('');
}).catch(()=>{$('link').textContent='server not reachable';$('link').className='bad'})}
poll();setInterval(poll,1000);
</script></body></html>"""


def main():
    global link
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default=None, help="serial port, e.g. /dev/ttyACM0 or COM5; 'none' for a practice run")
    ap.add_argument("--web-port", type=int, default=5000)
    args = ap.parse_args()

    global LIMIT_A, LIMIT_B
    LIMIT_A, LIMIT_B = load_limits()
    if args.port and args.port.lower() == "none":
        link = FakeUno()
        print("Practice run: no Uno connected.")
    else:
        import serial
        port = args.port or find_port()
        if not port:
            raise SystemExit("No Uno found. Plug it in, or pass --port (e.g. --port COM5).")
        link = serial.Serial(port, 9600, timeout=1)
        print(f"Uno on {port}. Waiting 2 s for it to reset...")
        time.sleep(2)

    threading.Thread(target=reader, daemon=True).start()
    threading.Thread(target=heartbeat, daemon=True).start()
    print(f"Open http://localhost:{args.web_port} (or this computer's IP from another device). Log: {LOG_FILE}")
    app.run(host="0.0.0.0", port=args.web_port, debug=False)


if __name__ == "__main__":
    main()
