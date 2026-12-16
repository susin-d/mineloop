#!/usr/bin/env python3
"""
MineLoop hub - runs on the bench laptop (Windows, Linux or macOS).

Step 1 of the hub: Station 2 water grading, plus the pit pump.
  * The Uno (running uno_grader.ino) is plugged into a laptop USB port.
  * Open the dashboard on the laptop at   http://localhost:5000
    or on a phone on the same hotspot at  http://<laptop IP>:5000  (printed at start).
  * The operator types the lab nephelometer reading; the hub decides the jar
    (A below the A limit, B up to the B limit, C above it / x / unreadable) and tells the Uno.
  * Grade limits come from grade_limits.json (not in the repo) - see code/bench/README.md.
  * The hub sends a heartbeat every second; if this program stops or the laptop sleeps,
    the Uno puts the outlet on C by itself within 5 s.
  * Every entry is appended to grading_log.csv (download from the dashboard).

Install:             py -m pip install flask pyserial      (Linux/macOS: python3 -m pip ...)
Run:                 py mineloop_hub.py                    (Windows: or double-click start_hub.bat)
Choose the Uno:      py mineloop_hub.py --port COM5        (when several USB boards are connected)
Practice (no Uno):   py mineloop_hub.py --port none
Run without an Uno:  py mineloop_hub.py --no-uno
Pit pump (NodeMCU, code/bench/pit_node): the node polls GET /node/pit every second;
the dashboard's Run/Stop buttons set what the hub answers. The hub stops the pump
when the level probe reads full or after --pump-max-run seconds (fill timeout).
Later steps add the Mega (Station 1) and SMS.
"""
import argparse
import csv
import json
import os
import socket
import threading
import time
from datetime import datetime

from flask import Flask, jsonify, request, send_file

LIMIT_A = None  # set in main() from load_limits()
LIMIT_B = None
HERE = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(HERE, "grading_log.csv")
PIT_LOG = os.path.join(HERE, "pit_log.csv")
NODE_LINK_S = 3          # pit node counts as connected if it called within this many seconds
PUMP_MAX_RUN_S = 180     # fill timeout; override with --pump-max-run
CSV_HEAD = ["no", "date", "time", "batch", "entered", "jar", "uno_confirmed", "mode"]

app = Flask(__name__)
lock = threading.Lock()
state = {"outlet": "C", "link": False, "msg": "", "rows": []}
pit = {"cmd": "stop", "level": None, "pump": None, "seen": 0.0, "run_started": None, "msg": "Pump stopped."}
uno = None


def load_limits():
    """Grade limits are bench working values kept OUT of the repository (AGENTS.md, D-16).
    Set them in environment variables MINELOOP_GRADE_A_BELOW / MINELOOP_GRADE_B_UP_TO,
    or in grade_limits.json next to this file (copy grade_limits.example.json)."""
    a, b = os.environ.get("MINELOOP_GRADE_A_BELOW"), os.environ.get("MINELOOP_GRADE_B_UP_TO")
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "grade_limits.json")
    if (a is None or b is None) and os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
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
    """Stands in for the Uno in practice mode."""
    def __init__(self):
        self.out = ["READY"]

    def write(self, data):
        for ch in data.decode():
            if ch in "ABC":
                self.out.append(f"OUTLET {ch}")
            elif ch == "H" and not state["link"]:
                self.out.append("LINK OK")

    def readline(self):
        time.sleep(0.05)
        return (self.out.pop(0) + "\n").encode() if self.out else b""


# USB IDs of genuine boards. Clones and USB-serial adapters often share the same
# generic chip (for example CH340), so those can only be told apart with --port.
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


def lan_ip():
    """This laptop's address on the hotspot (no data is sent), or None when offline."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))     # reserved test address: only selects the network card
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def jar_for(entry):
    t = entry.strip().lower()
    if t in ("a", "b", "c"):
        return t.upper()
    if t in ("", "x"):
        return "C"
    try:
        n = float(t)
        if n < 0:
            return "C"
    except ValueError:
        return "C"
    return "A" if n < LIMIT_A else "B" if n <= LIMIT_B else "C"


def send(cmd):
    if uno is None:          # --no-uno: Station 2 not connected
        return
    with lock:
        uno.write(cmd.encode())


def heartbeat():
    while True:
        try:
            send("H")
        except Exception as e:
            state["link"] = False
            state["msg"] = f"USB error: {e}"
        time.sleep(1)


def reader():
    while True:
        try:
            line = uno.readline().decode(errors="ignore").strip()
        except Exception:
            state["link"] = False
            time.sleep(0.5)
            continue
        if not line:
            continue
        state["msg"] = line
        if line.startswith("OUTLET "):
            jar = line.split()[1]
            state["outlet"] = jar
            for r in reversed(state["rows"]):
                if not r["confirmed"]:
                    if r["jar"] == jar:
                        r["confirmed"] = True
                    break
        elif line == "LINK OK":
            state["link"] = True
        elif line.startswith("FAULT"):
            state["link"] = False


def add_row(entered, jar, batch):
    now = datetime.now()
    row = {"no": len(state["rows"]) + 1, "date": now.strftime("%Y-%m-%d"), "time": now.strftime("%H:%M:%S"),
           "batch": batch, "entered": entered, "jar": jar, "confirmed": False}
    state["rows"].append(row)
    new = not os.path.exists(LOG_FILE)
    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(CSV_HEAD)
        w.writerow([row["no"], row["date"], row["time"], batch, entered, jar, "sent", "manual (lab nephelometer)"])
    return row


@app.post("/grade")
def grade():
    body = request.get_json(silent=True) or {}
    entered = str(body.get("ntu", "")).strip()[:20]
    batch = str(body.get("batch", "")).strip()[:40]
    jar = jar_for(entered)
    add_row(entered or "(blank)", jar, batch)
    send(jar)
    return jsonify(ok=True, jar=jar)


@app.post("/safe")
def safe():
    batch = str((request.get_json(silent=True) or {}).get("batch", "")).strip()[:40]
    add_row("C (safe button)", "C", batch)
    send("C")
    return jsonify(ok=True)


@app.post("/clear")
def clear():
    state["rows"] = []          # clears the screen only; grading_log.csv keeps everything
    return jsonify(ok=True)


# ------------------------------------------------------------ pit node (NodeMCU)
def pit_log(event):
    new = not os.path.exists(PIT_LOG)
    with open(PIT_LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["date", "time", "event", "level", "pump"])
        now = datetime.now()
        w.writerow([now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S"), event, pit["level"], pit["pump"]])


def pit_stop(reason):
    if pit["cmd"] == "run":
        pit_log("stop: " + reason)
    pit["cmd"] = "stop"
    pit["run_started"] = None
    pit["msg"] = "Pump stopped: " + reason


@app.get("/node/pit")
def node_pit():
    """Called by the NodeMCU every second. Answers whether the pump may run."""
    pit["level"] = "full" if request.args.get("level") == "full" else "ok"
    pit["pump"] = "on" if request.args.get("pump") == "on" else "off"
    pit["seen"] = time.time()
    if pit["cmd"] == "run":
        if pit["level"] == "full":
            pit_stop("level probe reached the line.")
        elif pit["run_started"] and time.time() - pit["run_started"] > PUMP_MAX_RUN_S:
            pit_stop(f"FILL TIMEOUT - level not reached in {PUMP_MAX_RUN_S} s. Check for a blockage.")
    return jsonify(pump=pit["cmd"])


@app.post("/pit/run")
def pit_run():
    if time.time() - pit["seen"] > NODE_LINK_S:
        pit["msg"] = "Pit node not connected - pump not started."
    elif pit["level"] == "full":
        pit["msg"] = "Level is already full - pump not started."
    else:
        pit["cmd"] = "run"
        pit["run_started"] = time.time()
        pit["msg"] = "Pump running until the level line."
        pit_log("run")
    return jsonify(ok=True, msg=pit["msg"])


@app.post("/pit/stop")
def pit_stop_route():
    pit_stop("operator pressed Stop.")
    return jsonify(ok=True)


@app.get("/state")
def get_state():
    return jsonify(outlet=state["outlet"], link=state["link"], msg=state["msg"], rows=state["rows"][-300:],
                   limit_a=LIMIT_A, limit_b=LIMIT_B,
                   pit={"link": time.time() - pit["seen"] <= NODE_LINK_S, "level": pit["level"],
                        "pump": pit["pump"], "cmd": pit["cmd"], "msg": pit["msg"]})


@app.get("/log.csv")
def log_csv():
    if not os.path.exists(LOG_FILE):
        return "no readings yet", 404
    return send_file(LOG_FILE, mimetype="text/csv", as_attachment=True,
                     download_name="mineloop_grading_" + datetime.now().strftime("%Y-%m-%d") + ".csv")


@app.get("/")
def page():
    return PAGE


PAGE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>MineLoop hub · grading</title>
<style>
:root{--bg:#0e1b21;--panel:#14262e;--line:#26404a;--ink:#e8eef0;--mute:#8fa7af;--A:#2ec4b6;--B:#ffb000;--C:#ff5a36;--go:#ff6b1a}
*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.45 system-ui,"Segoe UI",Roboto,sans-serif}
main{max-width:1180px;margin:0 auto;padding:18px 22px 30px}
header{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between}
h1{font-size:26px;margin:0}.sub{color:var(--mute);font-size:14px}
.mode{background:#5a3b00;color:#ffd894;padding:6px 12px;border-radius:6px;font-weight:700;font-size:14px}
.bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:16px 0}
button{font:inherit;font-weight:700;border:0;border-radius:10px;padding:12px 18px;cursor:pointer;color:#fff;background:#33404a;min-height:44px}
button.go{background:var(--go)}button:focus-visible,input:focus-visible{outline:3px solid #9cc7ff;outline-offset:2px}
.ok{color:#7be0b0;font-weight:700}.bad{color:#ff7b7b;font-weight:700}
.grid{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:16px}@media(max-width:820px){.grid{grid-template-columns:minmax(0,1fr)}}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:16px}
.lbl{font-size:13px;color:var(--mute);text-transform:uppercase;letter-spacing:.5px}
form{display:flex;gap:10px;flex-wrap:wrap;margin-top:8px}
input{font-size:34px;width:200px;padding:8px 12px;border-radius:10px;border:2px solid var(--line);background:#081116;color:#fff}
.hint{color:var(--mute);font-size:13px;margin-top:8px}
.jars{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-top:14px}
.jar{border:3px solid var(--line);border-radius:14px;padding:14px 8px;text-align:center;opacity:.4;transition:all .25s}
.jar b{display:block;font-size:48px;line-height:1.1}.jar .n{font-size:13px;color:var(--mute)}.jar.on{opacity:1;transform:translateY(-3px)}
#jA.on{border-color:var(--A);background:#2ec4b622}#jB.on{border-color:var(--B);background:#ffb00022}#jC.on{border-color:var(--C);background:#ff5a3622}
#jA b{color:var(--A)}#jB b{color:var(--B)}#jC b{color:var(--C)}
.counts{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:10px;text-align:center;font-size:14px;color:var(--mute)}
.counts strong{display:block;font-size:22px;color:var(--ink)}
.fig{position:relative;height:230px;margin-top:8px}.fig svg{position:absolute;inset:0;width:100%;height:100%}
table{width:100%;border-collapse:collapse;font-size:14px;margin-top:8px}th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left}
td.r{text-align:right;font-variant-numeric:tabular-nums}.logwrap{max-height:260px;overflow:auto}
.pill{display:inline-block;padding:1px 9px;border-radius:999px;font-weight:700;color:#081116}
a.btn{display:inline-flex;align-items:center;font-weight:700;border-radius:10px;padding:12px 18px;color:#fff;background:#33404a;text-decoration:none;min-height:44px}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
</style></head><body><main>
<header><div><h1>MineLoop hub · Station 2 water grading</h1>
<div class="sub">Laptop hub · type the lab nephelometer reading; the Uno swings the outlet to jar A, B or C.</div></div>
<span class="mode">MANUAL GRADING – operator reads the lab nephelometer</span></header>
<div class="bar"><span>Uno link: <span id="status" class="bad">…</span></span>
<label class="sub">Batch&nbsp;<input id="batch" style="font-size:16px;width:170px;padding:8px" placeholder="e.g. Batch 1"></label></div>
<div class="grid">
<section class="card"><div class="lbl">Nephelometer reading (NTU)</div>
<form id="f" autocomplete="off"><input id="ntu" inputmode="decimal" placeholder="NTU" aria-label="NTU reading" autofocus>
<button class="go">Route water</button><button type="button" id="safe">Send to C now</button></form>
<div class="hint">Press Enter to send. Meter over range (shows 1)? Type <b>x</b> → jar C.</div>
<div class="jars"><div class="jar" id="jA"><b>A</b><span id="tA">below A limit</span><div class="n">reuse for washing</div></div>
<div class="jar" id="jB"><b>B</b><span id="tB">up to B limit</span><div class="n">dust control, curing</div></div>
<div class="jar" id="jC"><b>C</b><span id="tC">above B limit</span><div class="n">back to the bag</div></div></div>
<div class="counts"><div><strong id="cA">0</strong>to A</div><div><strong id="cB">0</strong>to B</div><div><strong id="cC">0</strong>to C</div></div></section>
<section class="card"><div class="lbl">Readings this session</div>
<div class="fig"><svg id="chart" role="img" aria-label="NTU readings over this session with the grade limits"></svg></div>
<div class="sub">Shaded bands show grades A, B and C. Over-range entries plot at the top.</div></section></div>
<section class="card" style="margin-top:16px"><div class="lbl">Pit pump (NodeMCU)</div>
<div class="bar" style="margin:8px 0 0"><span>Node: <span id="pLink" class="bad">…</span></span><span>Level: <b id="pLevel">–</b></span><span>Pump: <b id="pPump">–</b></span>
<button class="go" id="pRun">Run pump</button><button id="pStop">Stop pump</button></div><div class="hint" id="pMsg"></div></section>
<section class="card" style="margin-top:16px"><div class="bar" style="margin:0;justify-content:space-between"><div class="lbl">Log (saved on the laptop in grading_log.csv)</div>
<div style="display:flex;gap:8px;flex-wrap:wrap"><a class="btn" href="/log.csv">Download CSV</a><button id="clear">Clear screen</button></div></div>
<div class="logwrap"><table><thead><tr><th>#</th><th>Time</th><th>Batch</th><th class="r">Entered</th><th>Jar</th><th>Uno confirmed</th></tr></thead><tbody id="log"></tbody></table></div></section>
</main><script>
{
const $=id=>document.getElementById(id);let LA=null,LB=null;let rows=[];
try{$('batch').value=localStorage.getItem('mlbatch')||''}catch(e){}
$('batch').oninput=()=>{try{localStorage.setItem('mlbatch',$('batch').value)}catch(e){}};
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const post=(u,b)=>fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})}).then(poll);
$('f').onsubmit=e=>{e.preventDefault();post('/grade',{ntu:$('ntu').value,batch:$('batch').value});$('ntu').value='';$('ntu').focus()};
$('safe').onclick=()=>post('/safe',{batch:$('batch').value});
$('pRun').onclick=()=>post('/pit/run');$('pStop').onclick=()=>post('/pit/stop');
$('clear').onclick=()=>{if(window.confirm('Clear the screen? (grading_log.csv on the laptop keeps everything)'))post('/clear')};
const chart=$('chart');
function draw(){const W=chart.clientWidth,H=chart.clientHeight;if(!W||!H)return;if(LA===null)return;const pL=40,pR=10,pT=10,pB=22,top=Math.round(LB*1.5);
const y=v=>pT+(H-pT-pB)*(1-Math.min(v,top)/top);
const pts=rows.map(r=>({v:/^\d+(\.\d+)?$/.test(String(r.entered).trim())?parseFloat(r.entered):(r.jar==='C'?top:null),j:r.jar})).filter(p=>p.v!==null);
const x=i=>pL+(pts.length<2?(W-pL-pR)/2:i*(W-pL-pR)/(pts.length-1));
let s=`<rect x="${pL}" y="${y(top)}" width="${W-pL-pR}" height="${y(LB)-y(top)}" fill="#ff5a36" opacity=".10"/><rect x="${pL}" y="${y(LB)}" width="${W-pL-pR}" height="${y(LA)-y(LB)}" fill="#ffb000" opacity=".10"/><rect x="${pL}" y="${y(LA)}" width="${W-pL-pR}" height="${y(0)-y(LA)}" fill="#2ec4b6" opacity=".12"/>`;
[0,LA,LB,top].forEach(v=>s+=`<text x="${pL-6}" y="${y(v)+4}" fill="#8fa7af" font-size="11" text-anchor="end">${v===top?top+'+':v}</text>`);
if(pts.length){s+=`<polyline fill="none" stroke="#e8eef0" stroke-width="2" points="${pts.map((p,i)=>x(i)+','+y(p.v)).join(' ')}"/>`;pts.forEach((p,i)=>s+=`<circle cx="${x(i)}" cy="${y(p.v)}" r="5" fill="var(--${p.j})"/>`)}
else s+=`<text x="${W/2}" y="${H/2}" fill="#8fa7af" font-size="13" text-anchor="middle">Readings appear here</text>`;
s+=`<text x="${pL}" y="${H-4}" fill="#8fa7af" font-size="11">first</text><text x="${W-pR}" y="${H-4}" fill="#8fa7af" font-size="11" text-anchor="end">latest</text>`;chart.innerHTML=s}
new ResizeObserver(draw).observe(chart);
function poll(){return fetch('/state').then(r=>r.json()).then(d=>{rows=d.rows;LA=d.limit_a;LB=d.limit_b;
const P=d.pit;$('pLink').textContent=P.link?'connected':'not connected';$('pLink').className=P.link?'ok':'bad';
$('pLevel').textContent=P.level===null?'–':(P.level==='full'?'FULL':'below line');$('pPump').textContent=P.pump===null?'–':(P.pump==='on'?'ON':'off');$('pMsg').textContent=P.msg;
$('tA').textContent='below '+LA+' NTU';$('tB').textContent=LA+' – '+LB+' NTU';$('tC').textContent='above '+LB+' NTU';
['A','B','C'].forEach(k=>{$('j'+k).classList.toggle('on',d.outlet===k);$('c'+k).textContent=rows.filter(r=>r.jar===k).length});
$('status').textContent=d.link?'connected':'NOT connected – outlet held at C';$('status').className=d.link?'ok':'bad';
$('log').innerHTML=rows.slice().reverse().map(r=>`<tr><td>${r.no}</td><td>${esc(r.time)}</td><td>${esc(r.batch)}</td><td class="r">${esc(r.entered)}</td><td><span class="pill" style="background:var(--${esc(r.jar)})">${esc(r.jar)}</span></td><td>${r.confirmed?'yes':'…'}</td></tr>`).join('');draw();
}).catch(()=>{$('status').textContent='Hub not reachable';$('status').className='bad'})}
poll();setInterval(poll,1000);
}
</script></body></html>"""


def main():
    global uno, LIMIT_A, LIMIT_B, PUMP_MAX_RUN_S
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default=None, help="Uno serial port (default: auto; e.g. COM5 on Windows, /dev/ttyACM0 on Linux); 'none' = practice")
    ap.add_argument("--web-port", type=int, default=5000)
    ap.add_argument("--no-uno", action="store_true", help="run without Station 2 (for example to test the pit node alone)")
    ap.add_argument("--pump-max-run", type=int, default=PUMP_MAX_RUN_S, help="fill timeout in seconds")
    args = ap.parse_args()
    LIMIT_A, LIMIT_B = load_limits()
    PUMP_MAX_RUN_S = args.pump_max_run
    print(f"Grade limits loaded: A below {LIMIT_A}, B up to {LIMIT_B} NTU. Fill timeout {PUMP_MAX_RUN_S} s.")
    if args.no_uno:
        uno = None
        print("Running without Station 2 (--no-uno).")
    elif args.port and args.port.lower() == "none":
        uno = FakeUno()
        print("Practice mode: no Uno.")
    else:
        import serial
        port = args.port or find_port()
        while not port:
            print("Waiting for the Uno on USB...")
            time.sleep(3)
            port = find_port()
        uno = serial.Serial(port, 9600, timeout=1)
        print(f"Uno on {port}; waiting 2 s for it to restart...")
        time.sleep(2)
    if uno is not None:
        threading.Thread(target=reader, daemon=True).start()
        threading.Thread(target=heartbeat, daemon=True).start()
    ip = lan_ip()
    print(f"Dashboard on this laptop: http://localhost:{args.web_port}")
    if ip:
        print(f"From a phone, and HUB_HOST for the pit node: {ip} (port {args.web_port})")
    else:
        print("No network: join the hotspot and restart the hub before using a phone or the pit node.")
    app.run(host="0.0.0.0", port=args.web_port, debug=False)


if __name__ == "__main__":
    main()
