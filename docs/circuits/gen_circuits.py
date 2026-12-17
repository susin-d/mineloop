"""Generate MineLoop per-station circuit SVGs into docs/circuits/."""
import sys
from html import escape
from pathlib import Path

OUT = Path(sys.argv[1])

C = {
    "v12": "#DC2626", "v5": "#EA580C", "gnd": "#1F2937", "sig": "#2563EB",
    "pwm": "#CA8A04", "usb": "#7C3AED", "wifi": "#0891B2", "lc_w": "#9CA3AF",
    "lc_g": "#16A34A",
}
FONT = "Inter, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"


class Svg:
    def __init__(self, w, h, title, subtitle):
        self.w, self.h = w, h
        self.parts = []
        self.add(f'<rect width="{w}" height="{h}" fill="#FFFFFF"/>')
        self.add(f'<rect width="{w}" height="{h}" fill="url(#grid)"/>')
        self.add(f'<rect x="0" y="0" width="{w}" height="72" fill="#0F172A"/>')
        self.text(32, 34, title, 22, "#FFFFFF", weight=700)
        self.text(32, 58, subtitle, 13, "#CBD5E1")
        self.text(w - 32, 34, "MineLoop · bench prototype", 13, "#94A3B8", anchor="end")
        self.text(w - 32, 58, "Source: github.com/susin-d/mineloop · Draft — confirm on real parts before power-up",
                  11, "#94A3B8", anchor="end")

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, size=12, fill="#0F172A", anchor="start", weight=400, italic=False):
        st = ' font-style="italic"' if italic else ""
        self.add(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
                 f'font-weight="{weight}"{st}>{escape(s)}</text>')

    def block(self, x, y, w, h, title, sub=None, fill="#F8FAFC", stroke="#334155", dash=False, r=8):
        d = ' stroke-dasharray="6 4"' if dash else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" '
                 f'stroke-width="1.6"{d}/>')
        self.text(x + w / 2, y + 22, title, 14, "#0F172A", "middle", 700)
        if sub:
            self.text(x + w / 2, y + 40, sub, 11, "#475569", "middle")

    def pins(self, x, y0, labels, side, spacing=32, stub=14):
        """Draw pins on the left (x = box left) or right (x = box right) edge; return label -> end point."""
        out = {}
        for i, lab in enumerate(labels):
            y = y0 + i * spacing
            if lab is None:
                continue
            if side == "R":
                ex = x + stub
                self.add(f'<line x1="{x}" y1="{y}" x2="{ex}" y2="{y}" stroke="#334155" stroke-width="2"/>')
                self.text(x - 8, y + 4, lab, 12, "#0F172A", "end", 600)
            else:
                ex = x - stub
                self.add(f'<line x1="{ex}" y1="{y}" x2="{x}" y2="{y}" stroke="#334155" stroke-width="2"/>')
                self.text(x + 8, y + 4, lab, 12, "#0F172A", "start", 600)
            self.add(f'<circle cx="{ex}" cy="{y}" r="3" fill="#FFFFFF" stroke="#334155" stroke-width="1.4"/>')
            out[lab] = (ex, y)
        return out

    def wire(self, pts, color, width=2.4, dash=False, label=None, lpos=None, lcolor=None):
        d = ' stroke-dasharray="7 5"' if dash else ""
        p = " ".join(f"{x},{y}" for x, y in pts)
        self.add(f'<polyline points="{p}" fill="none" stroke="{color}" stroke-width="{width}" '
                 f'stroke-linejoin="round" stroke-linecap="round"{d}/>')
        if label:
            lx, ly = lpos if lpos else ((pts[0][0] + pts[1][0]) / 2, pts[0][1] - 7)
            self.text(lx, ly, label, 11, lcolor or color, "middle", 600)

    def path(self, d, color, width=2.4):
        self.add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round"/>')

    def dot(self, x, y, color="#1F2937"):
        self.add(f'<circle cx="{x}" cy="{y}" r="4" fill="{color}"/>')

    def gnd(self, x, y):
        self.add(f'<line x1="{x}" y1="{y}" x2="{x}" y2="{y + 12}" stroke="{C["gnd"]}" stroke-width="2.4"/>')
        for i, half in enumerate((11, 7, 3)):
            yy = y + 12 + i * 4
            self.add(f'<line x1="{x - half}" y1="{yy}" x2="{x + half}" y2="{yy}" stroke="{C["gnd"]}" '
                     f'stroke-width="2"/>')

    def nc(self, x, y):
        self.add(f'<path d="M{x - 5},{y - 5} L{x + 5},{y + 5} M{x - 5},{y + 5} L{x + 5},{y - 5}" '
                 f'stroke="#94A3B8" stroke-width="2"/>')

    def estop_v(self, x, y1, y2, label_lines, lx=None):
        """Vertical normally-closed mushroom E-stop contact between y1 and y2 at x."""
        m1, m2 = y1 + (y2 - y1) * 0.3, y1 + (y2 - y1) * 0.7
        self.add(f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{m1}" stroke="{C["v12"]}" stroke-width="2.4"/>')
        self.add(f'<line x1="{x}" y1="{m2}" x2="{x}" y2="{y2}" stroke="{C["v12"]}" stroke-width="2.4"/>')
        self.add(f'<circle cx="{x}" cy="{m1}" r="3" fill="#FFF" stroke="#111" stroke-width="1.5"/>')
        self.add(f'<circle cx="{x}" cy="{m2}" r="3" fill="#FFF" stroke="#111" stroke-width="1.5"/>')
        # NC bridge bar resting across both contacts, plus mushroom head
        self.add(f'<line x1="{x + 6}" y1="{m1 - 2}" x2="{x + 6}" y2="{m2 + 2}" stroke="#111" stroke-width="2.4"/>')
        mid = (m1 + m2) / 2
        self.add(f'<line x1="{x + 6}" y1="{mid}" x2="{x + 26}" y2="{mid}" stroke="#111" stroke-width="1.6" '
                 f'stroke-dasharray="3 2"/>')
        self.add(f'<path d="M{x + 26},{mid - 11} A11,11 0 0 1 {x + 26},{mid + 11} Z" fill="#DC2626" stroke="#7F1D1D"/>')
        lx = lx if lx is not None else x + 48
        for i, s in enumerate(label_lines):
            self.text(lx, mid - 6 + i * 15, s, 12 if i == 0 else 11, "#7F1D1D" if i == 0 else "#475569",
                      weight=700 if i == 0 else 400)

    def button(self, x, y, label):
        """Momentary push button, terminals at (x, y) and (x+60, y)."""
        self.add(f'<circle cx="{x + 8}" cy="{y}" r="3.5" fill="#FFF" stroke="#111" stroke-width="1.5"/>')
        self.add(f'<circle cx="{x + 52}" cy="{y}" r="3.5" fill="#FFF" stroke="#111" stroke-width="1.5"/>')
        self.add(f'<line x1="{x}" y1="{y}" x2="{x + 5}" y2="{y}" stroke="{C["sig"]}" stroke-width="2.4"/>')
        self.add(f'<line x1="{x + 55}" y1="{y}" x2="{x + 60}" y2="{y}" stroke="{C["gnd"]}" stroke-width="2.4"/>')
        self.add(f'<line x1="{x + 4}" y1="{y - 12}" x2="{x + 56}" y2="{y - 12}" stroke="#111" stroke-width="2.4"/>')
        self.add(f'<line x1="{x + 30}" y1="{y - 12}" x2="{x + 30}" y2="{y - 24}" stroke="#111" stroke-width="2"/>')
        self.add(f'<line x1="{x + 22}" y1="{y - 24}" x2="{x + 38}" y2="{y - 24}" stroke="#111" stroke-width="2"/>')
        self.text(x + 30, y - 34, label, 11, "#334155", "middle", 600)

    def resistor_h(self, x1, x2, y, color, label):
        zig = []
        n, w = 6, (x2 - x1 - 16) / 6
        zig.append(f"M{x1},{y} L{x1 + 8},{y}")
        for i in range(n):
            zig.append(f"L{x1 + 8 + w * (i + 0.5)},{y + (-6 if i % 2 == 0 else 6)}")
        zig.append(f"L{x2 - 8},{y} L{x2},{y}")
        self.path(" ".join(zig), color)
        self.text((x1 + x2) / 2, y - 12, label, 11, "#334155", "middle", 600)

    def resistor_v(self, x, y1, y2, color, label):
        zig = [f"M{x},{y1} L{x},{y1 + 8}"]
        n, h = 6, (y2 - y1 - 16) / 6
        for i in range(n):
            zig.append(f"L{x + (-6 if i % 2 == 0 else 6)},{y1 + 8 + h * (i + 0.5)}")
        zig.append(f"L{x},{y2 - 8} L{x},{y2}")
        self.path(" ".join(zig), color)
        self.text(x + 14, (y1 + y2) / 2 + 4, label, 11, "#334155", "start", 600)

    def cap_v(self, x, y1, y2, label):
        mid = (y1 + y2) / 2
        self.add(f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{mid - 4}" stroke="{C["v5"]}" stroke-width="2.4"/>')
        self.add(f'<line x1="{x - 12}" y1="{mid - 4}" x2="{x + 12}" y2="{mid - 4}" stroke="#111" stroke-width="2.4"/>')
        self.add(f'<path d="M{x - 12},{mid + 6} Q{x},{mid + 1} {x + 12},{mid + 6}" fill="none" stroke="#111" '
                 f'stroke-width="2.4"/>')
        self.add(f'<line x1="{x}" y1="{mid + 3}" x2="{x}" y2="{y2}" stroke="{C["gnd"]}" stroke-width="2.4"/>')
        self.text(x + 18, mid + 4, label, 11, "#334155", "start", 600)
        self.text(x - 16, mid - 8, "+", 11, "#334155", "middle", 700)

    def notes(self, x, y, w, h, title, lines, warn=False):
        h = 50 + 17 * len(lines)
        fill, stroke, tc = ("#FFFBEB", "#D97706", "#92400E") if warn else ("#F1F5F9", "#94A3B8", "#0F172A")
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="{stroke}" '
                 f'stroke-width="1.4"/>')
        self.text(x + 14, y + 22, title, 13, tc, weight=700)
        yy = y + 42
        for ln in lines:
            bullet = not ln.startswith("  ")
            self.text(x + (14 if bullet else 26), yy, ("• " if bullet else "") + ln.strip(), 11.5, "#1E293B")
            yy += 17

    def legend(self, y, items):
        x = 32
        self.text(x, y + 4, "Wires:", 12, "#334155", weight=700)
        x += 54
        for color, lab, dash in items:
            d = ' stroke-dasharray="7 5"' if dash else ""
            self.add(f'<line x1="{x}" y1="{y}" x2="{x + 30}" y2="{y}" stroke="{color}" stroke-width="3"{d}/>')
            self.text(x + 38, y + 4, lab, 12, "#334155")
            x += 56 + len(lab) * 7.2
        self.dot(x + 10, y)
        self.text(x + 20, y + 4, "joined", 12, "#334155")
        x += 76
        self.text(x, y + 4, "Crossing without a dot = not joined", 12, "#64748B", italic=True)

    def render(self):
        head = (f'<?xml version="1.0" encoding="UTF-8"?>\n'
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" '
                f'height="{self.h}" font-family="{escape(FONT)}">\n'
                '<defs><pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse">'
                '<path d="M20 0 L0 0 0 20" fill="none" stroke="#E2E8F0" stroke-width="0.6"/></pattern>'
                '<marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                'orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#475569"/></marker></defs>\n')
        return head + "\n".join(self.parts) + "\n</svg>\n"


# ---------------------------------------------------------------- Station 1
def station1():
    s = Svg(1280, 860, "Station 1 — Dewatering weight (Arduino Mega 2560)",
            "Load cell → HX711 → Mega + 2.4\" TFT shield · sketch code/station1/mega_station1/mega_station1.ino")
    s.block(70, 110, 320, 520, "Arduino Mega 2560", "Station 1 · mega_station1.ino")
    s.block(96, 170, 268, 150, "2.4\" MCUFRIEND TFT shield", "plugs straight onto the Mega header",
            fill="#EEF2FF", stroke="#6366F1", dash=True)
    s.text(230, 236, "uses pins 2–9 and A0–A4", 12, "#3730A3", "middle", 600)
    s.text(230, 256, "shows weight, bag fill and status", 11, "#475569", "middle")
    s.text(230, 296, "(no separate wiring)", 11, "#475569", "middle", italic=True)
    m = s.pins(390, 400, ["5V", "GND", "22", "23", "24", "GND "], "R", 34)

    s.block(600, 360, 200, 230, "HX711", "24-bit load-cell amplifier", fill="#ECFDF5", stroke="#059669")
    hl = s.pins(600, 400, ["VCC", "GND", "DT", "SCK"], "L", 34)
    hr = s.pins(800, 390, ["E+", "E−", "A−", "A+", "B−", "B+"], "R", 32)

    s.wire([m["5V"], hl["VCC"]], C["v5"], label="5 V")
    s.wire([m["GND"], hl["GND"]], C["gnd"])
    s.wire([m["22"], hl["DT"]], C["sig"], label="DATA (DT)")
    s.wire([m["23"], hl["SCK"]], C["sig"], label="CLOCK (SCK)")

    # load cell
    s.add('<rect x="960" y="360" width="250" height="160" rx="10" fill="#F8FAFC" stroke="#334155" stroke-width="1.6"/>')
    s.text(1085, 384, "Load cell (1×, 4-wire bar)", 14, "#0F172A", "middle", 700)
    s.text(1085, 402, "full bridge · D-30", 11, "#475569", "middle")
    s.add('<rect x="1010" y="440" width="170" height="26" rx="3" fill="#CBD5E1" stroke="#475569"/>')
    s.add('<rect x="1010" y="466" width="40" height="22" fill="#64748B"/>')
    s.text(1030, 500, "fixed end", 10, "#475569", "middle")
    s.add('<line x1="1150" y1="440" x2="1150" y2="424" stroke="#475569" stroke-width="2" marker-end="url(#arr)"/>')
    s.text(1150, 498, "tray end", 10, "#475569", "middle")
    for i, (lab, col) in enumerate([("red", C["v12"]), ("black", C["gnd"]), ("white", C["lc_w"]), ("green", C["lc_g"])]):
        y = 390 + i * 32
        s.wire([hr[["E+", "E−", "A−", "A+"][i]], (960, y)], col, label=lab, lpos=(900, y - 6))
    s.nc(hr["B−"][0] + 8, hr["B−"][1])
    s.nc(hr["B+"][0] + 8, hr["B+"][1])
    s.text(850, 538, "B−, B+ not used", 11, "#64748B")

    # button
    s.wire([m["24"], (470, 536), (470, 690), (500, 690)], C["sig"], label="pin 24 (INPUT_PULLUP)", lpos=(452, 529))
    s.button(500, 690, "Tare button (momentary)")
    s.wire([(560, 690), (590, 690)], C["gnd"])
    s.gnd(590, 690)
    s.wire([m["GND "], (430, 570)], C["gnd"])
    s.gnd(430, 570)

    # USB to hub
    s.wire([(230, 630), (230, 700)], C["usb"], width=4)
    s.block(70, 700, 320, 64, "Hub laptop · USB port 1", "USB-B: board power + serial 9600 baud",
            fill="#F5F3FF", stroke="#7C3AED")

    s.notes(840, 100, 400, 236, "Wiring notes", [
        "Pins follow the bench build and its sketch (TFT shield).",
        "Load-cell colours vary by seller: confirm on the",
        "  cell's label. Negative reading under load → swap A+/A−.",
        "Bolt one end of the bar to the base; the tray",
        "  plate sits on the other end.",
        "Serial 9600 baud, Newline: t = tare (tray empty),",
        "  c<grams> = calibrate with a known weight.",
        "Paste the printed factor into calibrationFactor.",
        "Button on pin 24 tares the scale.",
    ])
    s.notes(640, 620, 600, 148, "Mega pin numbering", [
        "Mega pins are numbered 22, 23, 24 on the double header (no D prefix).",
        "5V and GND come from the two ends of the double header, because",
        "  the TFT shield covers pins 2–9, A0–A4 and the power header.",
        "No E-stop sense or alarm LED in this build: the E-stop cut is hard-wired.",
    ])
    s.legend(820, [(C["v5"], "5 V", False), (C["gnd"], "GND", False), (C["sig"], "Signal", False),
                   (C["lc_w"], "Load-cell bridge", False), (C["usb"], "USB", False)])
    return s


# ---------------------------------------------------------------- Station 2
def station2():
    s = Svg(1280, 880, "Station 2 — Water grading outlet (Arduino Uno)",
            "Turbidity sensor · SG90 outlet servo · 12 V filtrate transfer pump via relay · sketch code/station2/uno_grader/uno_grader.ino")
    s.block(70, 110, 300, 490, "Arduino Uno", "Station 2 · uno_grader.ino")
    u = s.pins(370, 150, ["5V", "GND", "A0"], "R", 30)
    u.update(s.pins(370, 340, ["D7"], "R"))
    u.update(s.pins(370, 580, ["D9"], "R"))
    s.text(86, 290, "D13 on-board LED = alarm", 11, "#475569")
    s.text(86, 470, "USB-B → hub laptop port 2", 11, "#7C3AED", weight=600)
    s.text(86, 486, "power + serial 9600 baud", 11, "#475569")
    s.add('<rect x="58" y="462" width="16" height="30" rx="2" fill="#7C3AED"/>')

    s.block(560, 92, 230, 148, "Turbidity sensor module", "analog output · model to confirm (O-03)",
            fill="#ECFEFF", stroke="#0891B2")
    t = s.pins(560, 150, ["VCC", "GND", "OUT"], "L", 30)
    s.wire([u["5V"], t["VCC"]], C["v5"], label="5 V (Uno)")
    s.wire([u["GND"], t["GND"]], C["gnd"])
    s.wire([u["A0"], t["OUT"]], C["sig"], label="analog OUT → A0", lpos=(470, 226))

    s.block(560, 282, 230, 188, "5 V relay module", "opto-isolated · active-LOW", fill="#FEF2F2", stroke="#DC2626")
    r = s.pins(560, 340, ["IN", "VCC", "GND"], "L", 32)
    rr = s.pins(790, 340, ["COM", "NO", "NC"], "R", 32)
    s.wire([u["D7"], r["IN"]], C["sig"], label="D7 pump relay")
    s.nc(rr["NC"][0] + 8, rr["NC"][1])

    s.block(560, 522, 230, 148, "SG90 servo", "aims outlet nozzle at jar A / B / C", fill="#FEFCE8", stroke="#CA8A04")
    sv = s.pins(560, 580, ["signal", "+5V", "GND"], "L", 32)
    # D9 with a hop over the 5 V rail at x=480
    s.path(f"M{u['D9'][0]},580 L474,580 A6,6 0 0 1 486,580 L{sv['signal'][0]},580", C["pwm"])
    s.text(430, 573, "D9 PWM", 11, C["pwm"], "middle", 600)

    # external 5 V supply
    s.block(70, 650, 300, 110, "External 5 V supply", "servo + relay only — not the Uno 5V pin",
            fill="#FFF7ED", stroke="#EA580C")
    s.pins(370, 700, ["+5V"], "R")
    s.pins(370, 736, ["−"], "R")
    s.wire([(384, 700), (480, 700)], C["v5"])
    s.wire([(480, 700), (480, 372), r["VCC"]], C["v5"], label="5 V ext", lpos=(510, 365))
    s.dot(480, 700)
    s.wire([(480, 612), sv["+5V"]], C["v5"])
    s.dot(480, 612)
    s.wire([(384, 736), (430, 736)], C["gnd"])
    s.cap_v(430, 700, 736, "470 µF")
    s.dot(430, 700, C["v5"])
    s.dot(430, 736)
    s.wire([(430, 736), (430, 760)], C["gnd"])
    s.gnd(430, 760)
    s.wire([r["GND"], (520, 404), (520, 430)], C["gnd"])
    s.gnd(520, 430)
    s.wire([sv["GND"], (520, 644), (520, 660)], C["gnd"])
    s.gnd(520, 660)
    s.text(470, 800, "All grounds joined: Uno GND, 5 V supply −, relay GND, servo GND", 11, "#334155", "middle", 600)

    # 12 V power path
    s.block(1010, 110, 200, 100, "12 V DC supply", "pumps only")
    p12 = s.pins(1010, 140, ["+12V"], "L")
    m12 = s.pins(1210, 180, ["−"], "R")
    s.wire([p12["+12V"], (900, 140), (900, 190)], C["v12"], label="+12 V", lpos=(950, 133))
    s.estop_v(900, 190, 270, ["Shared E-stop", "NC contact, ≥3 A", "hard-wired cut (D-15)"])
    s.wire([(900, 270), (900, 340), rr["COM"]], C["v12"])
    s.dot(900, 300, C["v12"])
    s.add(f'<line x1="900" y1="300" x2="1150" y2="300" stroke="{C["v12"]}" stroke-width="2.4" '
          'stroke-dasharray="7 5" marker-end="url(#arr)"/>')
    s.text(1025, 292, "to Station 3 feed-pump relay COM", 11, C["v12"], "middle", 600)

    s.block(1010, 340, 200, 130, "12 V filtrate", fill="#FEF2F2", stroke="#DC2626")
    s.text(1110, 380, "transfer pump", 14, "#0F172A", "middle", 700)
    s.text(1110, 400, "tray → turbidity chamber", 11, "#475569", "middle")
    s.text(1110, 416, "→ servo nozzle (D-89)", 11, "#475569", "middle")
    pp = s.pins(1010, 372, ["+"], "L")
    pm = s.pins(1210, 440, ["−"], "R")
    s.wire([rr["NO"], pp["+"]], C["v12"], label="switched +12 V")
    s.wire([pm["−"], (1250, 440), (1250, 180), m12["−"]], C["gnd"])

    s.notes(830, 510, 420, 268, "Behaviour (uno_grader.ino)", [
        "Hub sends A / B / C → servo to jar A, B or C.",
        "P / S → pump relay on / off (D7, LOW = on).",
        "Pump pauses 400 ms while the servo swings.",
        "Heartbeat H; power-up or 5 s without the hub",
        "  → pump OFF + outlet to Grade C, alarm LED on.",
        "A0 is read by turbidity_test.ino; uno_grader",
        "  takes the grade from the hub.",
        "E-stop cuts 12 V to both pumps without software.",
        "Verify the E-stop cut with a multimeter first.",
        "Relay NC is unused (pump off when de-energised).",
    ])
    s.legend(845, [(C["v12"], "12 V", False), (C["v5"], "5 V", False), (C["gnd"], "GND", False),
                   (C["sig"], "Signal", False), (C["pwm"], "Servo PWM", False)])
    return s


# ---------------------------------------------------------------- Station 3
def station3():
    s = Svg(1280, 960, "Station 3 — Pit feed pump & level stop (NodeMCU ESP8266, Uno backup)",
            "Relay-switched 12 V feed pump · screw-terminal level probe · sketches code/station3/pit_node and uno_pit")
    s.block(70, 110, 270, 330, "NodeMCU (ESP8266)", "Station 3 · pit_node.ino")
    n = s.pins(340, 180, ["D1", "VIN", "G"], "R", 40)
    n2 = s.pins(340, 360, ["D2", "G "], "R", 40)
    s.text(86, 322, "D4 on-board LED: lit while pump runs", 11, "#475569")
    s.text(86, 392, "Micro-USB: power (+ test serial", 11, "#7C3AED", weight=600)
    s.text(86, 408, "115200 baud)", 11, "#7C3AED", weight=600)
    s.add('<path d="M86,300 q14,-14 28,0 M92,306 q8,-8 16,0" fill="none" stroke="#0891B2" stroke-width="2"/>')
    s.text(122, 304, "Wi-Fi → hub :5001", 11, "#0891B2", weight=600)

    s.block(530, 112, 220, 178, "5 V relay module", "active-LOW · open-drain drive", fill="#FEF2F2", stroke="#DC2626")
    r = s.pins(530, 180, ["IN", "VCC", "GND"], "L", 40)
    rr = s.pins(750, 180, ["NC", "COM", "NO"], "R", 40)
    s.wire([n["D1"], r["IN"]], C["sig"], label="D1 pump relay")
    s.wire([n["VIN"], r["VCC"]], C["v5"], label="VIN (5 V from USB)")
    s.wire([n["G"], r["GND"]], C["gnd"])
    s.nc(rr["NC"][0] + 8, rr["NC"][1])

    s.block(530, 302, 220, 138, "Level probe", "2 screws at the level line", fill="#ECFEFF", stroke="#0891B2")
    lp = s.pins(530, 360, ["screw 1", "screw 2"], "L", 40)
    s.wire([n2["D2"], lp["screw 1"]], C["sig"], label="D2 (INPUT_PULLUP)")
    s.wire([n2["G "], lp["screw 2"]], C["gnd"])
    s.text(640, 428, "wet probe pulls D2 LOW → pump stops", 11, "#0E7490", "middle", 600)

    # 12 V path
    s.block(1010, 100, 200, 90, "12 V DC supply", "pump power")
    p12 = s.pins(1010, 130, ["+12V"], "L")
    m12 = s.pins(1210, 165, ["−"], "R")
    s.wire([p12["+12V"], (895, 130), (895, 140)], C["v12"], label="+12 V", lpos=(940, 123))
    s.estop_v(895, 140, 205, [])
    s.text(880, 146, "Shared E-stop (NC)", 12, "#7F1D1D", "end", 700)
    s.text(880, 161, "also feeds Station 2 relay", 11, "#475569", "end")
    s.wire([(895, 205), (895, 220), rr["COM"]], C["v12"])
    s.block(1010, 236, 200, 100, "DC submersible", fill="#FEF2F2", stroke="#DC2626")
    s.text(1110, 278, "feed pump", 14, "#0F172A", "middle", 700)
    s.text(1110, 298, "gravity feed = fallback (D-14)", 10, "#475569", "middle")
    pp = s.pins(1010, 260, ["+"], "L")
    pm = s.pins(1210, 305, ["−"], "R")
    s.wire([rr["NO"], pp["+"]], C["v12"], label="switched +12 V", lpos=(880, 253))
    s.wire([pm["−"], (1250, 305), (1250, 165), m12["−"]], C["gnd"])

    s.notes(800, 360, 440, 120, "Pit node behaviour", [
        "Never starts the pump on its own; runs only while the hub",
        "  answers run. No valid answer for 3 s → pump off.",
        "Relay pin LOW = on, released = off, so a 5 V module turns",
        "  fully off from 3.3 V logic (D-29).",
    ])

    # Backup panel
    s.add('<rect x="50" y="500" width="1190" height="380" rx="12" fill="#FAFAF9" stroke="#78716C" '
          'stroke-width="1.6" stroke-dasharray="8 5"/>')
    s.text(70, 528, "Backup if the NodeMCU fails — Arduino Uno running uno_pit.ino (D-64, D-65)", 15, "#44403C",
           weight=700)
    s.block(90, 550, 250, 300, "Arduino Uno", "Station 3 backup · uno_pit.ino")
    b = s.pins(340, 620, ["D7", "5V", "GND", "D2", "GND "], "R", 34)
    s.text(106, 800, "D13 LED: lit while pump runs", 11, "#475569")
    s.text(106, 820, "USB-B → hub (115200 baud,", 11, "#7C3AED", weight=600)
    s.text(106, 836, "hub --pit-uno <port>)", 11, "#7C3AED", weight=600)
    s.block(530, 556, 220, 160, "5 V relay module", "active-LOW (RELAY_ACTIVE_LOW)", fill="#FEF2F2", stroke="#DC2626")
    br = s.pins(530, 620, ["IN", "VCC", "GND"], "L", 34)
    s.wire([b["D7"], br["IN"]], C["sig"], label="D7 pump relay")
    s.wire([b["5V"], br["VCC"]], C["v5"], label="5 V")
    s.wire([b["GND"], br["GND"]], C["gnd"])
    s.block(530, 730, 220, 128, "Level probe", "same 2 screws", fill="#ECFEFF", stroke="#0891B2")
    blp = s.pins(530, 790, ["screw 1"], "L")
    blp2 = s.pins(530, 828, ["screw 2"], "L")
    s.wire([b["D2"], (440, 722), (440, 790), blp["screw 1"]], C["sig"], label="D2 (INPUT_PULLUP)", lpos=(420, 715))
    s.wire([b["GND "], (410, 756), (410, 828), blp2["screw 2"]], C["gnd"])
    s.notes(800, 560, 420, 290, "Backup notes", [
        "Relay COM / NO use the same 12 V path as above:",
        "  +12 V → shared E-stop (NC) → COM → NO → pump +.",
        "Uno sends PIT <boot> <seq> <full> <pump> each",
        "  second; the hub answers R (run) or S (stop).",
        "No answer for 3 s → pump off. Wet probe → stops",
        "  at once and will not start while wet.",
        "Test mode (no hub): type run / stop at 115200,",
        "  Newline; a test run stops itself after 60 s.",
        "In the USB monitor set this port to Pit on the",
        "  Overview page (any Uno is listed as Station 2).",
    ])
    s.legend(925, [(C["v12"], "12 V", False), (C["v5"], "5 V", False), (C["gnd"], "GND", False),
                   (C["sig"], "Signal", False)])
    return s


# ---------------------------------------------------------------- Hub + GSM
def hub():
    s = Svg(1280, 860, "Hub laptop & GSM link — how the stations connect",
            "Laptop hub (D-53) · USB to Station 1 and 2 · Wi-Fi to Station 3 · USB-serial adapter → Neoway M590E")
    s.block(70, 110, 290, 450, "Laptop (site hub)", "mineloop-hub · dashboard :5000", fill="#F5F3FF", stroke="#7C3AED")
    s.text(86, 470, "Charger plugged in, sleep off.", 11, "#475569")
    s.text(86, 486, "Fewer than 3 USB ports →", 11, "#475569")
    s.text(86, 502, "use a powered USB hub.", 11, "#475569")
    lp = s.pins(360, 150, ["USB 1"], "R")
    lp.update(s.pins(360, 210, ["USB 2"], "R"))
    lp.update(s.pins(360, 266, ["USB 4 (opt.)"], "R"))
    lp.update(s.pins(360, 340, ["USB 3"], "R"))
    lp.update(s.pins(360, 520, ["Wi-Fi"], "R"))

    s.block(560, 125, 260, 52, "Arduino Mega — Station 1", None, fill="#F8FAFC")
    s.text(690, 165, "station1 circuit · 9600 baud", 11, "#475569", "middle")
    s.block(560, 185, 260, 52, "Arduino Uno — Station 2", None)
    s.text(690, 225, "station2 circuit · 9600 baud", 11, "#475569", "middle")
    s.block(560, 245, 260, 44, "Uno pit backup — Station 3", None, dash=True)
    s.wire([lp["USB 1"], (560, 150)], C["usb"], width=3.2, label="USB A–B")
    s.wire([lp["USB 2"], (560, 210)], C["usb"], width=3.2, label="USB A–B")
    s.wire([lp["USB 4 (opt.)"], (560, 266)], C["usb"], width=3.2, dash=True)

    s.block(520, 315, 210, 190, "USB-serial adapter", "3.3 V logic (switch/jumper)", fill="#F8FAFC")
    a_l = s.pins(520, 340, ["USB"], "L")
    a = s.pins(730, 360, ["TXD", "GND", "RXD", "VCC"], "R", 34)
    s.wire([lp["USB 3"], a_l["USB"]], C["usb"], width=3.2)
    s.nc(a["VCC"][0] + 10, a["VCC"][1])
    s.text(625, 494, "VCC pin: leave unconnected", 10, "#64748B", "middle", italic=True)

    s.block(1000, 320, 220, 190, "Neoway M590E", "GSM modem · 2G only", fill="#ECFEFF", stroke="#0891B2")
    md = s.pins(1000, 360, ["RX", "GND", "TX"], "L", 34)
    s.text(1110, 440, "SIM: 2G-capable operator", 11, "#475569", "middle")
    s.text(1110, 458, "(no PINs or numbers in Git)", 10, "#64748B", "middle", italic=True)
    s.add('<line x1="1190" y1="320" x2="1190" y2="285" stroke="#0F172A" stroke-width="2"/>'
          '<path d="M1178,285 L1190,300 L1202,285" fill="none" stroke="#0F172A" stroke-width="2"/>')
    s.text(1170, 292, "antenna", 10, "#475569", "end")

    s.wire([a["TXD"], md["RX"]], C["sig"], label="TXD → RX")
    s.wire([a["GND"], md["GND"]], C["gnd"], label="common GND", lpos=(870, 387))
    # divider: modem TX —R1 1k— node —R2 2k— GND ; node → adapter RXD
    s.wire([a["RXD"], (790, 428)], C["sig"])
    s.dot(790, 428, C["sig"])
    s.resistor_h(830, 920, 428, C["sig"], "R1 1 kΩ")
    s.wire([(790, 428), (830, 428)], C["sig"])
    s.wire([(920, 428), md["TX"]], C["sig"])
    s.resistor_v(790, 428, 500, C["sig"], "R2 2 kΩ")
    s.gnd(790, 500)
    s.text(895, 540, "Divider only if modem TX is above 3.3 V — measure first", 11, "#92400E", "middle", 600)

    s.block(1000, 580, 220, 80, "12 V DC supply", "modem's own supply")
    s.wire([(1110, 580), (1110, 510)], C["v12"], width=3, label="DC jack", lpos=(1140, 550))
    s.text(1110, 690, "Never power the modem from the", 11, "#7F1D1D", "middle", 600)
    s.text(1110, 706, "laptop or adapter (TX bursts)", 11, "#7F1D1D", "middle", 600)

    s.block(520, 560, 200, 56, "Phone hotspot", "Wi-Fi 2.4 GHz", fill="#ECFEFF", stroke="#0891B2")
    s.wire([lp["Wi-Fi"], (440, 520), (440, 588), (520, 588)], C["wifi"], dash=True)
    s.wire([(720, 588), (800, 588)], C["wifi"], dash=True)
    s.block(800, 560, 170, 56, "NodeMCU pit node", "Station 3 · :5001", fill="#F8FAFC")
    s.wire([(620, 616), (620, 680)], C["wifi"], dash=True)
    s.block(520, 680, 200, 50, "Operator phone", "dashboard in browser", fill="#F8FAFC")

    s.notes(70, 600, 420, 150, "If the hub goes quiet", [
        "Station 2 Uno: pump OFF, outlet to Grade C (5 s).",
        "Station 3 pit node: pump off (3 s).",
        "Station 1 Mega: reports raw weight only.",
        "Faults need a manual operator restart.",
        "SMS via mineloop-sms needs an explicit go-ahead.",
    ])
    s.legend(820, [(C["usb"], "USB", False), (C["sig"], "Serial", False), (C["gnd"], "GND", False),
                   (C["v12"], "12 V", False), (C["wifi"], "Wi-Fi", True)])
    return s


for name, fn in [("station1-mega-dewatering.svg", station1), ("station2-uno-grading.svg", station2),
                 ("station3-pit-node.svg", station3), ("hub-gsm-links.svg", hub)]:
    (OUT / name).write_text(fn().render(), encoding="utf-8")
    print("wrote", name)
