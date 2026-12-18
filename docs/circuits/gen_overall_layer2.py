"""Redraw Layer 2 (station circuits + hub/GSM) of docs/mineloop-circuit-and-system-design.svg
with realistic top-view part models. Layers 1, 4, the control bus and the footer are kept.

Usage (from the repository root):
    python docs/circuits/gen_overall_layer2.py docs/mineloop-circuit-and-system-design.svg

The script replaces everything between the LAYER 2 column-1 marker and the
SITE COMMUNICATIONS BUS marker, so it can be re-run on its own output.
"""
import math
import re
import sys
from html import escape

START = "<!-- ==================== COLUMN 1: PIT NODE (STATION 3) ================= -->"
END_RE = re.compile(r"  <!-- =+ -->\n  <!-- SITE COMMUNICATIONS BUS")

W12, W5, WG, WS, WU = "#DC2626", "#EA580C", "#334155", "#2563EB", "#0D9488"
OUT = []


def a(s):
    OUT.append(s)


def t(x, y, s, size=9, fill="#0F172A", anchor="start", weight=400, extra=""):
    a(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
      f'font-weight="{weight}"{extra}>{escape(s)}</text>')


def r(x, y, w, h, fill, stroke="none", rx=0, sw=1, extra=""):
    a(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" '
      f'stroke="{stroke}" stroke-width="{sw}"{extra}/>')


def c(x, y, rad, fill, stroke="none", sw=1, extra=""):
    a(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rad}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{extra}/>')


def ln(x1, y1, x2, y2, col, sw=1, extra=""):
    a(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{col}" stroke-width="{sw}"{extra}/>')


def rounded(pts, rad=6):
    d = f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"
    for i in range(1, len(pts) - 1):
        (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[i + 1]
        l1, l2 = math.hypot(x1 - x0, y1 - y0), math.hypot(x2 - x1, y2 - y1)
        rr = min(rad, l1 / 2, l2 / 2)
        if rr < 0.5:
            d += f" L{x1:.1f},{y1:.1f}"
            continue
        ax, ay = x1 - (x1 - x0) / l1 * rr, y1 - (y1 - y0) / l1 * rr
        bx, by = x1 + (x2 - x1) / l2 * rr, y1 + (y2 - y1) / l2 * rr
        d += f" L{ax:.1f},{ay:.1f} Q{x1:.1f},{y1:.1f} {bx:.1f},{by:.1f}"
    d += f" L{pts[-1][0]:.1f},{pts[-1][1]:.1f}"
    return d


def wire(pts, col, sw=2.4, label=None, lpos=None, dash=False):
    """Jumper wire with a white halo so crossings read as over/under, not joins."""
    d = rounded(pts)
    a(f'<path d="{d}" fill="none" stroke="#FFFFFF" stroke-width="{sw + 3}" stroke-linecap="round" '
      f'stroke-linejoin="round"/>')
    da = ' stroke-dasharray="6 4"' if dash else ""
    a(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{sw}" stroke-linecap="round" '
      f'stroke-linejoin="round"{da}/>')
    for p in (pts[0], pts[-1]):
        c(p[0], p[1], 2.2, col, "#FFFFFF", 0.8)
    if label:
        lx, ly = lpos
        wlen = len(label) * 4.6 + 8
        r(lx - wlen / 2, ly - 7.5, wlen, 11, "#FFFFFF", col, 3, 0.7)
        t(lx, ly + 1, label, 7.5, col, "middle", 700)


def header(x, y, n, pitch=7.4, vertical=False):
    """Black female/male header with gold pins; returns pin centres."""
    if vertical:
        r(x - 3.6, y - 3.6, 7.2, pitch * (n - 1) + 7.2, "#111827", rx=1)
        pts = [(x, y + i * pitch) for i in range(n)]
    else:
        r(x - 3.6, y - 3.6, pitch * (n - 1) + 7.2, 7.2, "#111827", rx=1)
        pts = [(x + i * pitch, y) for i in range(n)]
    for px, py in pts:
        r(px - 1.6, py - 1.6, 3.2, 3.2, "#D4AF37", rx=0.4)
    return pts


def screw(x, y, rad=5):
    c(x, y, rad, "#CBD5E1", "#64748B", 0.8)
    ln(x - rad * 0.65, y - rad * 0.65, x + rad * 0.65, y + rad * 0.65, "#475569", 1.3)


def caption(x, y, title, sub=None, anchor="middle", col="#0F172A"):
    t(x, y, title, 9.5, col, anchor, 700)
    if sub:
        t(x, y + 11, sub, 8, "#64748B", anchor)


# ------------------------------------------------------------------ parts
def arduino_mega_flipped(x, y):
    """Mega 2560 rotated 180° (USB on the right): power/analog header on top, digital on the bottom."""
    W, H = 250, 131
    r(x, y, W, H, "url(#pcbTeal)", "#04646A", 6, 1.2)
    for hx, hy in [(x + 10, y + 10), (x + W - 40, y + 12), (x + 12, y + H - 12), (x + W - 12, y + H - 12)]:
        c(hx, hy, 3.4, "#F8FAFC", "#B0BEC5", 0.6)
    r(x + W - 10, y + 22, 26, 30, "url(#metal)", "#6B7280", 2, 0.8)          # USB-B
    r(x + W - 6, y + H - 44, 20, 26, "#111827", "#000", 2)                    # barrel jack
    a(f'<g transform="rotate(45 {x + 128} {y + 66})">')
    r(x + 108, y + 46, 40, 40, "#1F2937", "#0B0F14", 2)
    for k in range(9):
        ln(x + 111 + k * 4.2, y + 43, x + 111 + k * 4.2, y + 46, "#9CA3AF", 0.8)
        ln(x + 111 + k * 4.2, y + 86, x + 111 + k * 4.2, y + 89, "#9CA3AF", 0.8)
    a("</g>")
    t(x + 128, y + 69, "ATMEGA2560", 5.5, "#9CA3AF", "middle", 600, f' transform="rotate(45 {x + 128} {y + 66})"')
    t(x + 58, y + 62, "∞", 18, "#E0F7FA", "middle", 700)
    t(x + 58, y + 76, "ARDUINO", 7.5, "#E0F7FA", "middle", 700)
    t(x + 58, y + 86, "MEGA 2560", 7, "#E0F7FA", "middle", 600)
    r(x + 196, y + 64, 12, 12, "#E5E7EB", "#6B7280", 1)                       # reset button
    c(x + 202, y + 70, 3.5, "#DC2626")
    r(x + 186, y + 94, 34, 10, "#C0C7CF", "#6B7280", 1)                       # crystal can
    # headers: top = [A15..A8][A7..A0][VIN GND GND 5V 3V3 RST IOREF NC]
    top_names = [f"A{i}" for i in range(15, 7, -1)] + [f"A{i}" for i in range(7, -1, -1)] + \
                ["VIN", "GND", "GND", "5V", "3V3", "RST", "IOR", "NC"]
    tp = header(x + 22, y + 7, 8) + header(x + 87, y + 7, 8) + header(x + 156, y + 7, 8)
    # bottom = [21..14][0..7][8..13 GND AREF]
    bot_names = [str(i) for i in range(21, 13, -1)] + [str(i) for i in range(0, 8)] + \
                [str(i) for i in range(8, 14)] + ["GND", "AREF"]
    bp = header(x + 22, y + H - 7, 8) + header(x + 87, y + H - 7, 8) + header(x + 152, y + H - 7, 8)
    # 2x18 double header at the left end
    for col_x in (x + 6, x + 12):
        header(col_x, y + 26, 12, 6.6, vertical=True)
    pins = {}
    for nm, p in zip(top_names, tp):
        pins.setdefault("T" + nm, p)
        if nm in ("5V", "GND"):
            t(p[0], p[1] + 10, nm, 4.8, "#FFFFFF", "middle", 700, ' transform-origin="0 0"')
    pins["TGND2"] = tp[18]
    for nm, p in zip(bot_names, bp):
        pins["D" + nm] = p
        if nm in ("2", "3", "4", "5", "8", "GND"):
            t(p[0], p[1] - 6, nm, 5.2, "#FFFFFF", "middle", 700)
    t(x + 120, y + H - 16, "DIGITAL  (PWM~)", 5.5, "#E0F7FA", "middle", 600)
    t(x + 120, y + 20, "ANALOG IN                POWER", 5.5, "#E0F7FA", "middle", 600)
    return pins


def arduino_uno(x, y):
    W, H = 200, 154
    r(x, y, W, H, "url(#pcbTeal)", "#04646A", 6, 1.2)
    for hx, hy in [(x + 14, y + H - 12), (x + W - 12, y + 12), (x + W - 12, y + H - 40), (x + 66, y + 12)]:
        c(hx, hy, 3.4, "#F8FAFC", "#B0BEC5", 0.6)
    r(x - 12, y + 20, 34, 32, "url(#metal)", "#6B7280", 2, 0.8)               # USB-B
    r(x - 8, y + H - 46, 28, 28, "#111827", "#000", 2)                        # barrel
    r(x + 92, y + H - 60, 88, 20, "#1F2937", "#0B0F14", 1.5)                  # DIP-28
    for k in range(14):
        ln(x + 95 + k * 6.1, y + H - 63, x + 95 + k * 6.1, y + H - 60, "#9CA3AF", 1)
        ln(x + 95 + k * 6.1, y + H - 40, x + 95 + k * 6.1, y + H - 37, "#9CA3AF", 1)
    t(x + 136, y + H - 47, "ATMEGA328P", 6, "#9CA3AF", "middle", 600)
    r(x + 34, y + 70, 14, 30, "#111827", rx=2)                                # 16U2 / regulator
    t(x + 120, y + 66, "∞", 18, "#E0F7FA", "middle", 700)
    t(x + 120, y + 80, "ARDUINO  UNO", 7.5, "#E0F7FA", "middle", 700)
    c(x + 22, y + 66, 4, "#DC2626", "#7F1D1D", 0.6)                           # reset
    top_names = ["SCL", "SDA", "AREF", "GND", "13", "12", "11", "10", "9", "8"]
    tp = header(x + 58, y + 7, 10)
    tp2 = header(x + 136, y + 7, 8)
    bot1 = header(x + 76, y + H - 7, 8)
    bot2 = header(x + 140, y + H - 7, 6)
    pins = {}
    for nm, p in zip(top_names, tp):
        pins["D" + nm] = p
    for nm, p in zip([str(i) for i in range(7, -1, -1)], tp2):
        pins["D" + nm] = p
    for nm, p in zip(["NC", "IOR", "RST", "3V3", "5V", "GND", "GND2", "VIN"], bot1):
        pins[nm] = p
    for nm, p in zip([f"A{i}" for i in range(6)], bot2):
        pins[nm] = p
    for k in ("D9", "D7"):
        t(pins[k][0], pins[k][1] + 11, k[1:], 5.5, "#FFFFFF", "middle", 700)
    for k in ("5V", "GND", "A0"):
        t(pins[k][0], pins[k][1] - 7, k, 5, "#FFFFFF", "middle", 700)
    t(x + 160, y + 26, "DIGITAL (PWM~)", 5.5, "#E0F7FA", "middle", 600)
    t(x + 130, y + H - 18, "POWER        ANALOG IN", 5.5, "#E0F7FA", "middle", 600)
    return pins


def nodemcu(x, y):
    W, H = 110, 200
    r(x, y, W, H, "url(#pcbBlack)", "#000", 5, 1)
    r(x + 27, y + 6, 56, 74, "#1E3A8A", "#172554", 2)                         # ESP-12 module PCB
    a(f'<path d="M{x + 32},{y + 12} h8 v8 h8 v-8 h8 v8 h8 v-8 h8 v8 h6" fill="none" stroke="#D4AF37" '
      f'stroke-width="1.6"/>')                                                 # PCB antenna
    r(x + 30, y + 28, 50, 48, "url(#metal)", "#9CA3AF", 2, 0.8)               # RF shield can
    t(x + 55, y + 50, "ESP8266MOD", 6, "#374151", "middle", 700)
    t(x + 55, y + 60, "AI-THINKER", 4.8, "#4B5563", "middle")
    r(x + 40, y + 120, 30, 30, "#111827", rx=1)                               # CP2102
    t(x + 55, y + 138, "CP2102", 4.8, "#9CA3AF", "middle")
    for bx in (x + 30, x + 70):
        r(bx, y + 168, 10, 8, "#E5E7EB", "#6B7280", 1)                         # RST / FLASH
    r(x + 43, y + H - 6, 24, 12, "url(#metal)", "#6B7280", 2, 0.8)           # micro-USB
    t(x + 55, y + 100, "NodeMCU", 8, "#E5E7EB", "middle", 700)
    t(x + 55, y + 110, "ESP8266 · v2", 5.5, "#9CA3AF", "middle")
    L = ["A0", "RSV", "RSV", "SD3", "SD2", "SD1", "CMD", "SD0", "CLK", "GND", "3V3", "EN", "RST", "GND", "VIN"]
    R = ["D0", "D1", "D2", "D3", "D4", "3V3", "GND", "D5", "D6", "D7", "D8", "RX", "TX", "GND", "3V3"]
    lp = header(x + 8, y + 26, 15, 11.5, vertical=True)
    rp = header(x + W - 8, y + 26, 15, 11.5, vertical=True)
    pins = {}
    for nm, p in zip(L, lp):
        pins["L" + nm] = p
        used = nm in ("VIN", "GND")
        t(p[0] + 6, p[1] + 2, nm, 4.6, "#FDE68A" if used else "#9CA3AF", "start", 700 if used else 400)
    pins["LGND"] = lp[13]
    for nm, p in zip(R, rp):
        pins.setdefault("R" + nm, p)
        used = nm in ("D1", "D2", "GND")
        t(p[0] - 6, p[1] + 2, nm, 4.6, "#FDE68A" if used else "#9CA3AF", "end", 700 if used else 400)
    return pins


def relay_module(x, y, label_order=("NO", "COM", "NC"), hdr=("IN", "VCC", "GND")):
    W, H = 150, 80
    r(x, y, W, H, "url(#pcbBlue)", "#0B3B8C", 4, 1)
    c(x + 8, y + 8, 2.6, "#E5E7EB")
    c(x + 8, y + H - 8, 2.6, "#E5E7EB")
    r(x + 46, y + 10, 62, 52, "#2B6FDB", "#123E8C", 3, 1)                     # relay cube
    r(x + 46, y + 10, 62, 52, "url(#gloss)", rx=3)
    t(x + 77, y + 30, "SONGLE", 7, "#FFFFFF", "middle", 700)
    t(x + 77, y + 41, "SRD-05VDC-SL-C", 5.2, "#E0E7FF", "middle")
    t(x + 77, y + 51, "10A 250VAC", 5, "#C7D2FE", "middle")
    r(x + 20, y + 52, 14, 12, "#111827", rx=1)                                 # optocoupler
    c(x + 27, y + 18, 2.6, "#EF4444", "#7F1D1D", 0.5)                          # LEDs
    c(x + 37, y + 18, 2.6, "#22C55E", "#14532D", 0.5)
    r(x + W - 30, y + 6, 28, H - 12, "#1D4ED8", "#1E3A8A", 2, 1)              # screw terminal (blue)
    pins = {}
    for i, nm in enumerate(label_order):
        sy = y + 20 + i * 20
        screw(x + W - 16, sy)
        t(x + W - 34, sy + 2.5, nm, 5.5, "#FFFFFF", "end", 700)
        pins[nm] = (x + W - 2, sy)
    hp = header(x + 7, y + 24, 3, 14, vertical=True)
    for nm, p in zip(hdr, hp):
        pins[nm] = p
        t(p[0] + 6, p[1] + 2, nm, 5.2, "#FFFFFF", "start", 700)
    return pins


def hx711(x, y, top=("VCC", "GND", "DT", "SCK"), bottom=("E+", "E−", "A−", "A+", "B−", "B+")):
    """HX711 breakout turned 90°: 4-pin MCU header on top, 6-pin bridge header below."""
    W, H = 100, 58
    r(x, y, W, H, "url(#pcbGreen)", "#14532D", 3, 1)
    r(x + 34, y + 18, 32, 22, "#111827", rx=1)
    for k in range(8):
        ln(x + 36 + k * 4, y + 15, x + 36 + k * 4, y + 18, "#9CA3AF", 0.8)
        ln(x + 36 + k * 4, y + 40, x + 36 + k * 4, y + 43, "#9CA3AF", 0.8)
    t(x + 50, y + 32, "HX711", 6.5, "#D1D5DB", "middle", 700)
    r(x + 8, y + 22, 10, 6, "#A16207", rx=1)
    r(x + 80, y + 22, 10, 6, "#A16207", rx=1)
    tp = header(x + 26, y + 6, 4, 14)
    bp = header(x + 14, y + H - 6, 6, 14)
    pins = {}
    for nm, p in zip(top, tp):
        pins[nm] = p
        t(p[0], p[1] + 11, nm, 5, "#FFFFFF", "middle", 700)
    for nm, p in zip(bottom, bp):
        pins[nm] = p
        t(p[0], p[1] - 7, nm, 5, "#FFFFFF", "middle", 700)
    return pins


def load_cell(x, y):
    W, H = 150, 26
    r(x, y, W, H, "url(#alu)", "#6B7280", 2, 1)
    for hx in (x + 12, x + 26, x + W - 26, x + W - 12):
        c(hx, y + H / 2, 4, "#4B5563", "#1F2937", 0.6)
    r(x + 58, y + 5, 34, H - 10, "#F8FAFC", "#CBD5E1", 4, 0.8)                # epoxy over strain gauges
    t(x + 75, y + 16, "20 kg", 6, "#6B7280", "middle", 700)
    ln(x + 40, y + H, x + 40, y + H + 10, "#4B5563", 6)                        # fixed-end bolt
    r(x - 6, y + H + 10, 64, 8, "#94A3B8", "#475569", 1, 0.8)
    r(x + 92, y - 10, 64, 8, "#94A3B8", "#475569", 1, 0.8)
    ln(x + 110, y - 2, x + 110, y, "#4B5563", 6)
    # cable exits the free end
    a(f'<path d="M{x + W},{y + 13} q12,0 14,-10" fill="none" stroke="#1F2937" stroke-width="4" '
      f'stroke-linecap="round"/>')
    return {"cable": (x + W + 14, y + 3)}


def tact_button(x, y):
    r(x, y, 24, 24, "#9CA3AF", "#4B5563", 2, 1)
    c(x + 12, y + 12, 8, "#111827", "#000", 0.8)
    c(x + 10, y + 10, 2.5, "#374151")
    for lx in (x + 4, x + 20):
        ln(lx, y - 5, lx, y, "#9CA3AF", 2)
        ln(lx, y + 24, lx, y + 29, "#9CA3AF", 2)
    return {"a": (x + 4, y - 5), "b": (x + 20, y + 29)}


def contact_block(x, y, label="NC"):
    r(x, y, 30, 36, "#E5E7EB", "#6B7280", 3, 1)
    r(x + 4, y + 4, 22, 10, "#16A34A", rx=2)
    t(x + 15, y + 12, label, 6.5, "#FFFFFF", "middle", 700)
    screw(x + 9, y + 26, 4)
    screw(x + 21, y + 26, 4)
    return {"a": (x + 9, y + 22), "b": (x + 21, y + 30)}


def led_and_resistor(x, y):
    """Vertical 1 kΩ resistor (x, y..y+40) then a 5 mm red LED below it."""
    ln(x, y, x, y + 6, "#9CA3AF", 1.4)
    r(x - 4, y + 6, 8, 26, "#E8D5B0", "#A78B5C", 3, 0.8)
    for k, colr in enumerate(["#7C4A1E", "#111827", "#DC2626", "#D4AF37"]):
        r(x - 4, y + 10 + k * 5, 8, 2.2, colr)
    ln(x, y + 32, x, y + 42, "#9CA3AF", 1.4)
    a(f'<path d="M{x - 6},{y + 62} v-12 a6,6 0 0 1 12,0 v12 z" fill="#EF4444" fill-opacity="0.85" '
      f'stroke="#991B1B" stroke-width="0.8"/>')
    r(x - 7.5, y + 60, 15, 3, "#DC2626", "#991B1B", 1, 0.6)
    c(x - 2, y + 49, 1.6, "#FFFFFF", extra=' opacity="0.7"')
    ln(x - 2.5, y + 63, x - 2.5, y + 72, "#9CA3AF", 1.4)
    ln(x + 2.5, y + 63, x + 2.5, y + 70, "#9CA3AF", 1.4)
    return {"top": (x, y), "bot": (x - 2.5, y + 72)}


def estop(x, y, s=64):
    r(x, y, s, s, "#FACC15", "#A16207", 6, 1.4)
    c(x + s / 2, y + s / 2, s * 0.36, "#FDE68A", "#CA8A04", 1)
    c(x + s / 2, y + s / 2, s * 0.3, "url(#redKnob)", "#7F1D1D", 1.2)
    c(x + s / 2 - 5, y + s / 2 - 6, s * 0.08, "#FFFFFF", extra=' opacity="0.45"')
    t(x + s / 2, y + 8, "EMERGENCY", 5.5, "#7C2D12", "middle", 700)
    t(x + s / 2, y + s - 3, "STOP", 5.5, "#7C2D12", "middle", 700)
    r(x + s / 2 - 16, y + s, 32, 12, "#16A34A", "#14532D", 2, 0.8)            # NC contact block
    t(x + s / 2, y + s + 9, "NC", 6, "#FFFFFF", "middle", 700)
    return {"a": (x + s / 2 - 12, y + s + 12), "b": (x + s / 2 + 12, y + s + 12)}


def psu_mesh(x, y, w=130, h=64, volts="12V DC"):
    r(x, y, w, h, "url(#metal)", "#4B5563", 3, 1.2)
    r(x + 6, y + 6, w - 44, h - 12, "url(#mesh)", "#9CA3AF", 2, 0.6)
    r(x + w - 34, y + 4, 30, h - 8, "#111827", rx=2)                            # terminal strip
    labels = ["L", "N", "⏚", "−V", "+V"]
    pins = {}
    for i, nm in enumerate(labels):
        sy = y + 10 + i * ((h - 20) / 4)
        screw(x + w - 24, sy, 3.6)
        t(x + w - 14, sy + 2.5, nm, 5.5, "#FDE68A" if "V" in nm else "#D1D5DB", "start", 700)
        pins[nm] = (x + w, sy)
    t(x + (w - 40) / 2 + 4, y + h / 2 + 3, volts, 9, "#111827", "middle", 800)
    return pins


def wall_adapter(x, y, volts="5V 2A"):
    r(x, y, 46, 54, "#1F2937", "#000", 6, 1)
    r(x + 6, y + 8, 34, 18, "#374151", rx=2)
    t(x + 23, y + 20, volts, 6.5, "#F9FAFB", "middle", 700)
    ln(x + 16, y - 6, x + 16, y, "#9CA3AF", 3)
    ln(x + 30, y - 6, x + 30, y, "#9CA3AF", 3)
    a(f'<path d="M{x + 23},{y + 54} q0,14 18,14" fill="none" stroke="#111827" stroke-width="3"/>')
    r(x + 40, y + 62, 30, 16, "#111827", rx=3)                                  # barrel → screw adapter
    r(x + 52, y + 63, 18, 14, "#15803D", rx=1)
    screw(x + 56, y + 70, 2.8)
    screw(x + 66, y + 70, 2.8)
    t(x + 56, y + 87, "+", 8, W5, "middle", 700)
    t(x + 66, y + 87, "−", 8, WG, "middle", 700)
    return {"+": (x + 56, y + 76), "-": (x + 66, y + 76)}


def cap_470(x, y):
    r(x, y, 16, 26, "#1E3A8A", "#0B1F4D", 3, 0.8)
    r(x + 10, y, 6, 26, "#93C5FD", rx=2, extra=' opacity="0.75"')
    t(x + 13, y + 16, "−", 6, "#1E3A8A", "middle", 700)
    ln(x + 4, y + 26, x + 4, y + 34, "#9CA3AF", 1.4)
    ln(x + 12, y + 26, x + 12, y + 34, "#9CA3AF", 1.4)
    t(x + 8, y - 4, "470µF", 6.5, "#1E3A8A", "middle", 700)
    return {"+": (x + 4, y + 34), "-": (x + 12, y + 34)}


def pump_12v(x, y, w=86, leads_right=True):
    """Small 12 V DC submersible pump, side view: black body, white outlet nozzle."""
    r(x, y + 6, w, 28, "url(#pumpBody)", "#000", 8, 1)
    for k in range(5):
        ln(x + 10 + k * 5, y + 10, x + 10 + k * 5, y + 30, "#4B5563", 1.6)       # inlet slots
    r(x + w - 4, y + 13, 14, 14, "#111827", rx=2)
    r(x + 30, y - 6, 12, 14, "#E5E7EB", "#9CA3AF", 2, 0.8)                       # outlet
    if w >= 60:
        t(x + 58, y + 24, "12V DC", 6.5, "#D1D5DB", "middle", 700)
    ex = x + w + 10
    a(f'<path d="M{ex},{y + 17} q8,0 10,-6" fill="none" stroke="{W12}" stroke-width="2"/>')
    a(f'<path d="M{ex},{y + 23} q8,0 10,6" fill="none" stroke="#111827" stroke-width="2"/>')
    return {"+": (ex + 10, y + 11), "-": (ex + 10, y + 29)}


def level_vessel(x, y, w=118, h=104):
    r(x, y + 10, w, h - 10, "#E0F2FE", "#7DD3FC", 4, 1.4, ' fill-opacity="0.5"')
    a(f'<path d="M{x + 2},{y + 46} q{w / 4},-5 {w / 2},0 t{w / 2 - 4},0 V{y + h - 2} H{x + 2} Z" '
      f'fill="url(#sludge)"/>')
    ln(x - 4, y + 46, x + w + 4, y + 46, "#0369A1", 1, ' stroke-dasharray="4 3"')
    t(x + w - 4, y + 42, "level line", 6.5, "#0369A1", "end", 600)
    r(x + 34, y, 50, 12, "#F1F5F9", "#64748B", 2, 0.8)                           # probe lid strip
    screw(x + 46, y + 6, 4)
    screw(x + 72, y + 6, 4)
    for px in (x + 46, x + 72):
        r(px - 2, y + 12, 4, 36, "url(#metal)", "#6B7280", 1, 0.6)              # stainless rods
    t(x + w / 2, y + h + 12, "Feed vessel · 2-screw level probe", 7.5, "#0E7490", "middle", 700)
    return {"s1": (x + 46, y + 2), "s2": (x + 72, y + 2)}


def turbidity(x, y, order=("OUT", "VCC", "GND")):
    """Probe (left) on a cable to its blue signal board (right)."""
    r(x, y, 28, 18, "#111827", rx=3)                                              # cap
    r(x + 2, y + 18, 24, 44, "#E5E7EB", "#9CA3AF", 3, 0.8, ' fill-opacity="0.9"')
    r(x + 9, y + 44, 10, 18, "#FFFFFF", "#9CA3AF", 0.5)                           # U-gap
    c(x + 6, y + 52, 2.2, "#60A5FA")
    c(x + 22, y + 52, 2.2, "#F87171")
    t(x + 14, y + 74, "probe", 6.5, "#64748B", "middle")
    a(f'<path d="M{x + 14},{y} q0,-14 30,-12 t30,16" fill="none" stroke="#111827" stroke-width="3"/>')
    bx, by = x + 70, y - 2
    r(bx, by, 64, 36, "url(#pcbBlue)", "#0B3B8C", 3, 1)
    r(bx + 6, by + 8, 14, 14, "#111827", rx=1)
    r(bx + 26, by + 6, 10, 8, "#F59E0B", rx=1)                                    # trim pot
    t(bx + 31, by + 26, "A/D", 5, "#FFFFFF", "middle", 700)
    hp = header(bx + 46, by + 8, 3, 10, vertical=True)
    pins = {}
    for nm, p in zip(order, hp):
        pins[nm] = (p[0] + 18, p[1])
        ln(p[0], p[1], p[0] + 18, p[1], "#9CA3AF", 1.2)
        t(p[0] - 5, p[1] + 2, nm, 4.8, "#FFFFFF", "end", 700)
    return pins


def sg90(x, y):
    """Top view: translucent blue body, mounting tabs, white horn, 3-wire lead."""
    r(x - 10, y + 12, 76, 8, "#3B82F6", "#1E40AF", 2, 0.8, ' fill-opacity="0.75"')
    r(x, y, 56, 32, "#3B82F6", "#1E3A8A", 3, 1, ' fill-opacity="0.9"')
    c(x - 5, y + 16, 2, "#FFFFFF")
    c(x + 61, y + 16, 2, "#FFFFFF")
    c(x + 16, y + 16, 9, "#2563EB", "#1E3A8A", 0.8)
    a(f'<path d="M{x + 16},{y + 12} L{x + 50},{y + 14} L{x + 50},{y + 18} L{x + 16},{y + 20} Z" '
      f'fill="#F8FAFC" stroke="#94A3B8" stroke-width="0.8"/>')
    c(x + 16, y + 16, 4, "#F8FAFC", "#94A3B8", 0.8)
    t(x + 38, y + 29, "SG90", 6, "#DBEAFE", "middle", 700)
    for k, colr in enumerate(["#F59E0B", W12, "#7C2D12"]):
        a(f'<path d="M{x + 56},{y + 24 + k * 2.5} q14,0 18,{8 + k * 6}" fill="none" stroke="{colr}" '
          f'stroke-width="1.8"/>')
    r(x + 66, y + 34, 22, 30, "#111827", rx=2)                                    # 3-pin connector
    pins = {}
    for k, nm in enumerate(("SIG", "+5V", "GND")):
        py = y + 40 + k * 9
        c(x + 88, py, 1.6, "#D4AF37")
        pins[nm] = (x + 88, py)
    return pins


def laptop(x, y, w=300, h=196):
    sh = h - 34
    r(x, y, w, sh, "#1F2937", "#111827", 8, 1.4)
    r(x + 8, y + 8, w - 16, sh - 14, "#0B1220", "#334155", 3, 0.8)
    c(x + w / 2, y + 4, 1.6, "#475569")
    a(f'<path d="M{x - 14},{y + sh} H{x + w + 14} L{x + w + 6},{y + h - 6} Q{x + w / 2},{y + h + 2} '
      f'{x - 6},{y + h - 6} Z" fill="url(#alu)" stroke="#6B7280" stroke-width="1"/>')
    r(x + w / 2 - 28, y + sh + 4, 56, 4, "#9CA3AF", rx=2)
    for k in range(3):
        r(x + w + 4, y + sh + 6 + k * 7, 8, 4.5, "#111827", rx=1)                # USB-A ports
    return (x + 8, y + 8, w - 16, sh - 14)


def ch340(x, y):
    r(x, y + 8, 22, 22, "url(#metal)", "#6B7280", 1, 0.8)                         # USB-A plug
    r(x + 22, y, 78, 38, "#B91C1C", "#7F1D1D", 3, 1)
    r(x + 32, y + 12, 18, 14, "#111827", rx=1)
    t(x + 41, y + 34, "CH340G", 5, "#FECACA", "middle", 700)
    r(x + 56, y + 6, 12, 8, "#FACC15", rx=1)                                       # 3V3/5V jumper
    t(x + 62, y + 22, "3V3", 5, "#FEF08A", "middle", 700)
    hp = header(x + 92, y + 5, 4, 9.4, vertical=True)
    pins = {}
    for nm, p in zip(("TXD", "RXD", "GND", "VCC"), hp):
        pins[nm] = p
        t(p[0] - 6, p[1] + 2, nm, 4.8, "#FFFFFF", "end", 700)
    return {"usb": (x, y + 19), **pins}


def m590e(x, y):
    W, H = 132, 92
    r(x, y, W, H, "url(#pcbGreen)", "#14532D", 4, 1)
    r(x + 34, y + 14, 56, 46, "url(#metal)", "#6B7280", 2, 0.8)
    t(x + 62, y + 33, "NEOWAY", 7, "#1F2937", "middle", 800)
    t(x + 62, y + 43, "M590E", 7, "#1F2937", "middle", 700)
    t(x + 62, y + 53, "GSM 900/1800", 4.8, "#374151", "middle")
    r(x + 92, y + 62, 34, 24, "#D4AF37", "#92400E", 2, 0.8)                        # SIM holder
    r(x + 96, y + 66, 26, 16, "#E5E7EB", rx=1)
    t(x + 109, y + 77, "SIM", 5.5, "#6B7280", "middle", 700)
    r(x + W - 18, y + 4, 12, 10, "#D4AF37", "#92400E", 1, 0.6)                    # antenna pad + spring
    a(f'<path d="M{x + W - 12},{y + 4} ' + " ".join(f"l{(-1) ** k * 4},-3" for k in range(8)) +
      '" fill="none" stroke="#9CA3AF" stroke-width="1.6"/>')
    t(x + W - 4, y - 26, "antenna", 6.5, "#64748B", "end")
    r(x + 6, y + 62, 24, 22, "#111827", rx=2)                                      # DC jack
    c(x + 18, y + 73, 4, "#374151")
    
    hp = header(x + 8, y + 14, 3, 11, vertical=True)
    pins = {"dc": (x + 18, y + 84)}
    for nm, p in zip(("RX", "TX", "GND"), hp):
        pins[nm] = p
        t(p[0] + 6, p[1] + 2, nm, 5, "#FFFFFF", "start", 700)
    return pins


def phone(x, y):
    r(x, y, 34, 62, "#111827", "#000", 6, 1)
    r(x + 3, y + 7, 28, 46, "#1E293B", rx=2)
    for k in range(3):
        r(x + 6, y + 11 + k * 12, 22, 8, "#334155", rx=1.5)
    c(x + 17, y + 57, 2, "#374151")
    for rad in (7, 12, 17):
        a(f'<path d="M{x + 44 + rad * 0.2},{y + 10 - rad * 0.4} a{rad},{rad} 0 0 1 {rad * 0.6},{rad * 0.6}" '
          f'fill="none" stroke="#7C3AED" stroke-width="1.6" stroke-linecap="round"/>')


def resistor_inline(x1, y, x2, label):
    mid = (x1 + x2) / 2
    r(mid - 11, y - 4, 22, 8, "#E8D5B0", "#A78B5C", 3, 0.8)
    for k, colr in enumerate(["#7C4A1E", "#111827", "#DC2626"]):
        r(mid - 7 + k * 5, y - 4, 2.2, 8, colr)
    t(mid, y - 7, label, 6.5, "#92400E", "middle", 700)


def notes(x, y, w, title, lines, title_col="#334155"):
    h = 22 + 14 * len(lines)
    r(x, y, w, h, "#F8FAFC", "#CBD5E1", 7, 1)
    t(x + 10, y + 16, title, 10, title_col, "start", 700)
    for i, (s, col) in enumerate(lines):
        t(x + 10, y + 31 + i * 14, s, 9, col, "start", 600 if col != "#475569" else 400)
    return h


def card(x0, w, fill, line, title, tcol):
    a(f'<rect x="{x0}" y="286" width="{w}" height="620" rx="10" fill="#FFFFFF" stroke="#CBD5E1" '
      f'stroke-width="1.2" filter="url(#cardShadow)"/>')
    a(f'<rect x="{x0}" y="286" width="{w}" height="32" rx="10" fill="{fill}"/>')
    a(f'<rect x="{x0}" y="308" width="{w}" height="10" fill="{fill}"/>')
    a(f'<line x1="{x0}" y1="318" x2="{x0 + w}" y2="318" stroke="{line}" stroke-width="1"/>')
    t(x0 + 14, 307, title, 12.5, tcol, "start", 700)


GREY = "#475569"
RED = "#B91C1C"


# ------------------------------------------------------------------ columns (local coords, origin = card x, y 318)
def breadboard_rail(x, y, w):
    """Breadboard power-rail strip: + row at y+6, − row at y+16."""
    r(x, y, w, 22, "#F8FAFC", "#CBD5E1", 2, 1)
    ln(x + 4, y + 2, x + w - 4, y + 2, W12, 1)
    ln(x + 4, y + 20, x + w - 4, y + 20, "#2563EB", 1)
    for k in range(int((w - 16) / 6)):
        hx = x + 10 + k * 6
        if k % 6 == 5:
            continue
        r(hx - 1, y + 5, 2, 2, "#94A3B8")
        r(hx - 1, y + 15, 2, 2, "#94A3B8")
    t(x + 3, y + 9, "+", 7, W12, "start", 700)
    t(x + 3, y + 19, "−", 7, "#2563EB", "start", 700)
    return y + 6, y + 16


def column_a():
    card(24, 430, "#EEF2FF", "#C7D2FE", "CIRCUIT A · PIT NODE (STATION 3 — PUMP & LEVEL)", "#3730A3")
    a('<g transform="translate(24,318)">')
    nm = nodemcu(16, 16)
    caption(71, 248, "NodeMCU (ESP8266)", "Wi-Fi 2.4 GHz · pit_node")
    rl = relay_module(204, 16)
    caption(279, 109, "5 V relay module", "active-LOW · opto-isolated")
    lv = level_vessel(276, 150)
    psu = psu_mesh(14, 290, 132, 70, "12V DC")
    caption(72, 376, "12 V DC PSU", None)
    es = estop(176, 284, 60)
    caption(206, 376, "E-STOP (NC, ≥3 A)", None, col=RED)
    pm = pump_12v(282, 302, 84)
    caption(330, 354, "12 V feed pump", None)

    wire([nm["RD1"], (150, nm["RD1"][1]), (150, rl["IN"][1]), rl["IN"]], WS, label="D1 → IN", lpos=(176, 34))
    vin, gl = nm["LVIN"], nm["LGND"]
    wire([vin, (8, vin[1]), (8, 268), (184, 268), (184, rl["VCC"][1]), rl["VCC"]], W5,
         label="VIN 5V", lpos=(150, 268))
    wire([gl, (3, gl[1]), (3, 276), (194, 276), (194, rl["GND"][1]), rl["GND"]], WG)
    wire([nm["RD2"], (140, nm["RD2"][1]), (140, 132), (lv["s2"][0], 132), lv["s2"]], WS,
         label="D2 level sense", lpos=(240, 132))
    g = nm["RGND"]
    wire([g, (160, g[1]), (160, 140), (lv["s1"][0], 140), lv["s1"]], WG)
    wire([psu["+V"], (164, psu["+V"][1]), (164, 362), (es["a"][0], 362), es["a"]], W12, sw=2.8)
    wire([es["b"], (es["b"][0], 366), (262, 366), (262, 280), (420, 280), (420, rl["COM"][1]), rl["COM"]],
         W12, sw=2.8, label="E-stop → COM", lpos=(372, 280))
    wire([rl["NO"], (412, rl["NO"][1]), (412, pm["+"][1]), pm["+"]], W12, sw=2.8, label="NO → +",
         lpos=(412, 120))
    wire([pm["-"], (404, pm["-"][1]), (404, 390), (156, 390), (156, psu["−V"][1]), psu["−V"]], WG, sw=2.8)
    r(14, 400, 402, 34, "#FEF2F2", "#FCA5A5", 6, 1)
    t(24, 414, "Safety rule: the E-stop breaks 12V+ directly, independent of software (D-15, D-40).", 8.8,
      RED, "start", 700)
    t(24, 427, "The Mega TFT build has no E-stop sense input; the cut is hard-wired only.", 8.8, GREY)
    notes(14, 444, 402, "Protocol & Variants:", [
        ("• Wi-Fi HTTP poll (1 Hz): GET /node/pit → {\"pump\":\"run\"|\"stop\"}", GREY),
        ("• Uno backup (uno_pit, USB --pit-uno): relay D7, probe D2, 3 s WD", GREY),
        ("• Field target: ESP32 node with local watchdog & level shutoff", GREY),
        ("• Relay driven open-drain so a 5 V module turns fully off (D-29)", GREY),
        ("• Watchdog / boot safe state: pump relay OFF", RED),
    ])
    a("</g>")


def mega_tft(x, y):
    """Mega 2560 (blue clone, USB on the left) with the 2.4" TFT shield on the Uno-style headers.
    Only the 2x18 double header at the right end stays free; Mega pins are numbered (22, 23, 24), no D prefix."""
    W, H = 250, 131
    r(x, y, W, H, "url(#pcbNavy)", "#0B1F4D", 6, 1.2)
    r(x - 12, y + 18, 32, 32, "url(#metal)", "#6B7280", 2, 0.8)               # USB-B
    r(x - 8, y + H - 44, 26, 26, "#111827", "#000", 2)                         # barrel jack
    for hx, hy in [(x + W - 34, y + 10), (x + W - 34, y + H - 10)]:
        c(hx, hy, 3.4, "#F8FAFC", "#B0BEC5", 0.6)
    t(x + 200, y + 72, "MEGA", 12, "#E0E7FF", "middle", 800, f' transform="rotate(-90 {x + 200} {y + 66})"')
    t(x + 214, y + 72, "2560", 7, "#C7D2FE", "middle", 700, f' transform="rotate(-90 {x + 214} {y + 66})"')
    r(x + 176, y + 92, 12, 12, "#E5E7EB", "#6B7280", 1)
    c(x + 182, y + 98, 3.5, "#DC2626")
    c(x + 180, y + 30, 2, "#22C55E")
    t(x + 186, y + 32, "ON", 5, "#E0E7FF", "start", 700)
    # 2x18 double header: row 0 = 5V, rows 1..16 = 22/23 .. 52/53, row 17 = GND
    xi, xo = x + W - 20, x + W - 12
    header(xi, y + 10, 18, 6.6, vertical=True)
    header(xo, y + 10, 18, 6.6, vertical=True)
    pins = {"5V": (xo, y + 10), "5Vi": (xi, y + 10), "GND": (xo, y + 10 + 17 * 6.6), "GNDi": (xi, y + 10 + 17 * 6.6)}
    for k in range(1, 17):
        py = y + 10 + k * 6.6
        pins[str(20 + 2 * k)] = (xi, py)
        pins[str(21 + 2 * k)] = (xo, py)
    t(xi - 5, y + 12, "5V", 4.8, "#FDE68A", "end", 700)
    t(xi - 5, y + 12 + 6.6, "22", 4.8, "#FDE68A", "end", 700)
    t(xi - 5, y + 12 + 13.2, "24", 4.8, "#FDE68A", "end", 700)
    t(xi - 5, y + 12 + 6.6 * 8, "36", 4.8, "#C7D2FE", "end")
    t(xi - 5, y + 12 + 6.6 * 16, "52", 4.8, "#C7D2FE", "end")
    t(xi - 5, y + 12 + 6.6 * 17, "GND", 4.8, "#FDE68A", "end", 700)
    # TFT shield on the Uno-style headers (covers pins 2-9 and A0-A4)
    r(x - 4, y - 6, 172, H + 12, "#D62828", "#7F1D1D", 3, 1.2)
    for k in range(22):
        c(x + 2 + k * 7.6, y - 2, 1.2, "#D4AF37")
        c(x + 2 + k * 7.6, y + H + 2, 1.2, "#D4AF37")
    r(x + 6, y + 4, 152, H - 8, "#111827", "#000", 3)
    r(x + 12, y + 10, 140, H - 20, "#1D4ED8", rx=1)
    r(x + 12, y + 10, 140, 16, "#BFDBFE", rx=1)
    t(x + 82, y + 21, "Empty – waiting", 7, "#1E3A8A", "middle", 700)
    r(x + 22, y + 40, 120, 12, "none", "#E0E7FF", 0, 0.8)
    t(x + 22, y + 37, "0 g", 5, "#E0E7FF")
    t(x + 142, y + 37, "2000 g", 5, "#E0E7FF", "end")
    t(x + 82, y + 70, "Geotube bag weight", 7, "#E0E7FF", "middle")
    t(x + 82, y + 82, "Not calibrated yet", 7, "#E0E7FF", "middle")
    t(x + 82, y + 94, "Serial: t, c500", 7, "#E0E7FF", "middle")
    r(x + 12, y + H - 22, 140, 12, "#3B82F6", rx=1)
    t(x + 82, y + H - 13, "MineLoop  Station 1", 6, "#FFFFFF", "middle", 700)
    return pins


def hx711_v(x, y, left=("VCC", "SCK", "DT", "GND"), right=("E+", "E−", "A−", "A+", "B−", "B+")):
    """HX711 breakout standing upright: 4-pin MCU header on the left, 6-pin bridge header on the right."""
    W, H = 58, 100
    r(x, y, W, H, "url(#pcbGreen)", "#14532D", 3, 1)
    r(x + 18, y + 36, 22, 30, "#111827", rx=1)
    for k in range(6):
        ln(x + 15, y + 39 + k * 4.6, x + 18, y + 39 + k * 4.6, "#9CA3AF", 0.8)
        ln(x + 40, y + 39 + k * 4.6, x + 43, y + 39 + k * 4.6, "#9CA3AF", 0.8)
    t(x + 29, y + 96, "HX711", 6, "#D1D5DB", "middle", 700)
    r(x + 22, y + 74, 14, 8, "#A16207", rx=1)
    lp = header(x + 6, y + 18, 4, 14, vertical=True)
    rp = header(x + W - 6, y + 12, 6, 14, vertical=True)
    pins = {}
    for nm, p in zip(left, lp):
        pins[nm] = p
        t(p[0] + 6, p[1] + 2, nm, 4.8, "#FFFFFF", "start", 700)
    for nm, p in zip(right, rp):
        pins[nm] = p
        t(p[0] - 6, p[1] + 2, nm, 4.8, "#FFFFFF", "end", 700)
    return pins


def column_b():
    card(472, 430, "#F0FDFA", "#99F6E4", "CIRCUIT B · STATION 1 (DEWATERING WEIGHT)", "#115E59")
    a('<g transform="translate(472,318)">')
    mg = mega_tft(18, 24)
    caption(100, 176, "Arduino Mega 2560 + 2.4\" TFT shield", "mega_station1 · USB port 1 · 9600 baud")
    hx = hx711_v(300, 26)
    t(329, 140, "HX711 24-bit ADC", 7.5, "#0F172A", "middle", 700)
    bt = tact_button(300, 170)
    lc = load_cell(20, 210)
    t(95, 262, "4-wire bar load cell", 9.5, "#0F172A", "middle", 700)

    v5, p23, p22, p24, gnd = mg["5V"], mg["23"], mg["22"], mg["24"], mg["GND"]
    wire([v5, (292, v5[1]), (292, hx["VCC"][1]), hx["VCC"]], W5, label="5V", lpos=(282, v5[1] - 1))
    wire([p23, (286, p23[1]), (286, hx["SCK"][1]), hx["SCK"]], WS)
    wire([p22, (p22[0], p22[1] + 3.3), (280, p22[1] + 3.3), (280, hx["DT"][1]), hx["DT"]], WS)
    t(329, 18, "22 → DT · 23 → SCK", 7, WS, "middle", 700)
    wire([p24, (p24[0], p24[1] + 3.3), (274, p24[1] + 3.3), (274, 160), (bt["a"][0], 160), bt["a"]], WS,
         label="24 tare", lpos=(292, 152))
    wire([gnd, (268, gnd[1])], WG)
    wire([(268, gnd[1]), (268, hx["GND"][1]), hx["GND"]], WG)
    wire([(268, gnd[1]), (268, 212), (bt["b"][0], 212), bt["b"]], WG, label="GND", lpos=(292, 212))
    c(268, gnd[1], 3, WG)
    cx, cy = lc["cable"]
    for k, (nmk, col) in enumerate([("E+", W12), ("E−", "#111827"), ("A−", "#9CA3AF"), ("A+", "#16A34A")]):
        p = hx[nmk]
        wire([(cx + k * 1.5, cy), (cx + k * 1.5, 222 + k * 4), (372 + k * 5, 222 + k * 4), (372 + k * 5, p[1]), p],
             col, sw=1.8)
    notes(14, 272, 402, "Pins (mega_station1 · TFT build, as wired on the bench)", [
        ("• HX711 DT → 22 · SCK → 23 · VCC/GND → 5V/GND at the double-header ends", GREY),
        ("• Tare button: 24 → GND · TFT shield occupies pins 2–9 and A0–A4", GREY),
        ("• Load cell: red E+ · black E− · white A− · green A+ · B± unused (confirm colours)", GREY),
    ], "#115E59")
    notes(14, 352, 402, "Load-cell dewatering & flowless water accounting (D-04, D-30)", [
        ("• Bench: one 4-wire bar cell bolted to base and tray plate.", GREY),
        ("• During DRAIN, bag weight drop (Δkg) credits water to the confirmed grade.", GREY),
        ("• Weight spikes filtered; sequence counter detects frozen telemetry.", GREY),
        ("• Negative reading under load → swap A+ and A−.", GREY),
    ], "#0F172A")
    notes(14, 446, 402, "Protocol & Safety:", [
        ("• USB serial 9600 (power + data from laptop hub USB port 1)", GREY),
        ("• Serial Monitor: t = tare, c<grams> = calibrate; paste the factor into the sketch", GREY),
        ("• TFT shows bag weight, fill bar and calibration status", GREY),
        ("• No E-stop sense or alarm LED in this build: the E-stop cut is hard-wired", RED),
    ])
    a("</g>")


def column_c():
    card(920, 430, "#EFF6FF", "#BFDBFE", "CIRCUIT C · STATION 2 (GRADING & FILTRATE PUMP)", "#1E40AF")
    a('<g transform="translate(920,318)">')
    sv = sg90(30, 22)
    caption(60, 16, "SG90 diverter servo", None)
    t(14, 104, "A 30° · B 90° · C 150°", 7, "#92400E", "start", 700)
    rl = relay_module(264, 10, label_order=("NO", "COM", "NC"), hdr=("VCC", "GND", "IN"))
    caption(339, 104, "5 V relay (D7)", None)
    rp, rm = breadboard_rail(14, 118, 250)
    un = arduino_uno(130, 196)
    caption(380, 300, "Arduino Uno", "USB 9600 · uno_grader")
    tb = turbidity(170, 372, order=("VCC", "GND", "OUT"))
    caption(296, 450, "Turbidity / HW-201 sensor", "lab NTU mode until calibrated (D-24)")
    wa = wall_adapter(14, 160, "5V 2A")
    caption(44, 270, "Ext. 5 V PSU", "servo + relay only")
    cp = cap_470(160, 80)
    r(322, 110, 92, 24, "#FEF2F2", W12, 4, 1)
    t(368, 120, "12V+ via shared", 7, RED, "middle", 700)
    t(368, 130, "E-stop (NC, ≥3 A)", 7, RED, "middle", 700)
    pm = pump_12v(330, 156, 50)
    caption(424, 226, "12 V filtrate pump", "→ chamber & servo nozzle", anchor="end")

    # rail feed and capacitor
    wire([wa["+"], (wa["+"][0], 246), (92, 246), (92, rp)], W5)
    wire([wa["-"], (wa["-"][0], 252), (104, 252), (104, rm)], WG)
    wire([cp["+"], (cp["+"][0], rp)], W5, sw=1.6)
    wire([cp["-"], (cp["-"][0] + 2, cp["-"][1] + 4), (cp["-"][0] + 2, rm)], WG, sw=1.6)
    # servo from the rail, D9 from the Uno
    wire([(136, rp), (136, sv["+5V"][1]), sv["+5V"]], W5)
    wire([(128, rm), (128, sv["GND"][1]), sv["GND"]], WG)
    d9, d7 = un["D9"], un["D7"]
    wire([d9, (d9[0], sv["SIG"][1]), sv["SIG"]], "#CA8A04", label="D9 PWM", lpos=(d9[0], 170))
    # relay from the rail, D7 straight up to IN
    wire([(254, rp), (254, rl["VCC"][1]), rl["VCC"]], W5)
    wire([(260, rm), (260, rl["GND"][1]), rl["GND"]], WG)
    wire([d7, (d7[0], 100), (rl["IN"][0], 100), rl["IN"]], WS, label="D7", lpos=(d7[0] + 14, 170))
    # turbidity on 5V / GND / A0 (nested so nothing crosses)
    v5, gu, a0 = un["5V"], un["GND"], un["A0"]
    wire([v5, (v5[0], 364), (316, 364), (316, tb["VCC"][1]), tb["VCC"]], W5, label="5V", lpos=(v5[0] - 14, 364))
    wire([gu, (gu[0], 358), (322, 358), (322, tb["GND"][1]), tb["GND"]], WG)
    wire([a0, (a0[0], 352), (328, 352), (328, tb["OUT"][1]), tb["OUT"]], WS, label="A0", lpos=(a0[0] + 26, 352))
    wire([(104, 252), (104, 300), (122, 300)], WG, dash=True)
    t(20, 300, "ext GND → Uno GND", 6.5, "#64748B", "start")
    # 12 V side
    wire([rl["COM"], (420, rl["COM"][1]), (420, 122), (414, 122)], W12, sw=2.8)
    wire([rl["NO"], (426, rl["NO"][1]), (426, pm["+"][1]), pm["+"]], W12, sw=2.8)
    wire([pm["-"], (414, pm["-"][1]), (414, 198)], WG, sw=2.8)
    t(410, 206, "to 12V − (PSU)", 6.8, WG, "end", 700)
    notes(14, 470, 402, "Protocol & Safety:", [
        ("• USB 9600 (hub port 2) · A/B/C, P/S, H (1 Hz) · 400 ms pump pause on swing", GREY),
        ("• Uno → hub: READY, LINK <seq> <jar> <on|off>, OUTLET, FAULT", GREY),
        ("• Servo + relay on the external 5 V rail with 470 µF, not the Uno 5V pin", GREY),
        ("• 5 s watchdog / fault / E-stop → pump OFF + outlet to Grade C", RED),
    ])
    a("</g>")


def column_d():
    card(1368, 448, "#F5F3FF", "#DDD6FE", "LAYER 3 · SITE HUB (LAPTOP) & OFFLINE GSM", "#5B21B6")
    a('<g transform="translate(1368,318)">')
    LX, LY, LW, LH = 28, 14, 290, 200
    sx, sy, sw_, shh = laptop(LX, LY, LW, LH)
    t(sx + 8, sy + 14, "Site Hub — Bench Laptop (D-53)", 9.5, "#F8FAFC", "start", 700)
    t(sx + sw_ - 8, sy + 14, "mineloop-hub (Rust)", 8, "#34D399", "end", 600)
    tiles = [
        ("Batch State Machine", ["SAFE → IDLE → FILL → DOSE", "→ BAG_FILL → DRAIN → READY"], "#38BDF8"),
        ("Local Web Dashboard", ["127.0.0.1:5000 (offline)", "USB monitor · Ask MineLoop"], "#A78BFA"),
        ("Water & Telemetry Log", ["Flowless L/grade (Δweight)", "CSV / SQLite outbox"], "#34D399"),
        ("CRM Hub Agent", ["Outbox sync + 10 s status", "SMS jobs → mineloop-sms"], "#FBBF24"),
    ]
    tw, th = (sw_ - 24) / 2, 52
    for i, (tt, ls, accent) in enumerate(tiles):
        tx, ty = sx + 8 + (i % 2) * (tw + 8), sy + 22 + (i // 2) * (th + 6)
        r(tx, ty, tw, th, "#1E293B", "#334155", 4, 0.8)
        r(tx, ty, 3, th, accent, rx=1)
        t(tx + 8, ty + 14, tt, 8.5, "#E2E8F0", "start", 700)
        for k, s in enumerate(ls):
            t(tx + 8, ty + 28 + k * 11, s, 7.3, "#94A3B8")
    t(sx + 8, sy + shh - 5, "Charger in · sleep off · powered USB hub if < 3 ports", 6.8, "#64748B")
    psy = LY + LH - 34 + 6
    for k, (lab, col) in enumerate([("USB 1 → Mega", WU), ("USB 2 → Uno", WS), ("USB 3 → GSM", "#7C3AED")]):
        t(LX + LW + 18, psy + k * 7 + 4.5, lab, 6.3, col, "start", 700)
    phone(380, 26)
    t(397, 102, "Operator phone", 7.5, "#0F172A", "middle", 700)
    t(397, 112, "hotspot · Wi-Fi 2.4G", 7, "#7C3AED", "middle", 600)
    t(397, 122, "pit node joins it", 7, "#64748B", "middle")

    r(14, 252, 420, 244, "#F8FAFC", "#94A3B8", 8, 1.2)
    t(26, 270, "OFFLINE CELLULAR GSM (mineloop-sms)", 10.5, "#0F172A", "start", 700)
    ch = ch340(36, 296)
    caption(86, 348, "USB-serial adapter", "CH340 · 3.3 V logic")
    mo = m590e(278, 296)
    caption(344, 410, "Neoway M590E (2G)", "AT commands · 2G SIM")
    # USB 3 cable
    u3 = (LX + LW + 12, psy + 14 + 2)
    wire([u3, (u3[0] + 6, u3[1]), (u3[0] + 6, 238), (20, 238), (20, ch["usb"][1]), ch["usb"]], "#7C3AED", sw=3.2,
         label="USB 3", lpos=(170, 238))
    tx, rx, gd, vc = ch["TXD"], ch["RXD"], ch["GND"], ch["VCC"]
    wire([tx, (230, tx[1]), (230, mo["RX"][1]), mo["RX"]], WU, label="TXD → RX", lpos=(196, tx[1] - 8))
    wire([rx, (200, rx[1]), (200, mo["TX"][1]), (214, mo["TX"][1])], WU)
    resistor_inline(214, mo["TX"][1], 248, "1 kΩ*")
    wire([(248, mo["TX"][1]), mo["TX"]], WU)
    c(200, mo["TX"][1], 3, WU)
    wire([(200, mo["TX"][1]), (200, 334)], WU)
    a('<g transform="rotate(90 200 345)">')
    resistor_inline(189, 345, 211, "")
    a("</g>")
    t(208, 348, "2 kΩ*", 6.5, "#92400E", "start", 700)
    wire([(200, 356), (200, 366)], WG)
    c(200, 366, 3, WG)
    wire([gd, (186, gd[1]), (186, 366), (262, 366), (262, mo["GND"][1]), mo["GND"]], WG, label="GND",
         lpos=(232, 366))
    t(vc[0] + 6, vc[1] + 3, "VCC: n/c", 6.5, "#94A3B8", "start", 600)
    # 12 V wall adapter, barrel straight into the modem jack
    r(198, 420, 46, 54, "#1F2937", "#000", 6, 1)
    r(204, 428, 34, 18, "#374151", rx=2)
    t(221, 440, "12V 1A", 6.5, "#F9FAFB", "middle", 700)
    ln(214, 474, 214, 480, "#9CA3AF", 3)
    ln(228, 474, 228, 480, "#9CA3AF", 3)
    a(f'<path d="M244,436 C268,436 296,436 296,{mo["dc"][1] + 6}" fill="none" stroke="#111827" stroke-width="3.2"/>')
    r(291, mo["dc"][1], 10, 8, "#111827", rx=1)
    t(258, 460, "12 V own PSU", 7.5, RED, "start", 700)
    t(258, 470, "never USB-powered", 6.8, RED, "start")
    notes(26, 384, 156, "GSM rules", [
        ("*divider only if modem", GREY),
        ("  TX > 3.3 V (measure)", GREY),
        ("• 160-septet SMS limit", GREY),
        ("• fault alerts + buyer SMS", GREY),
    ])
    a("</g>")


DEFS = """
    <!-- Realistic part fills (Layer 2) -->
    <linearGradient id="pcbTeal" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0A9BA2"/><stop offset="1" stop-color="#027A80"/></linearGradient>
    <linearGradient id="pcbBlue" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1D63C9"/><stop offset="1" stop-color="#114BA3"/></linearGradient>
    <linearGradient id="pcbGreen" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1F8A43"/><stop offset="1" stop-color="#166B33"/></linearGradient>
    <linearGradient id="pcbNavy" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1E3A8A"/><stop offset="1" stop-color="#172554"/></linearGradient>
    <linearGradient id="pcbBlack" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#26303D"/><stop offset="1" stop-color="#151B24"/></linearGradient>
    <linearGradient id="metal" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#F3F4F6"/><stop offset="0.5" stop-color="#C7CCD3"/><stop offset="1" stop-color="#9AA1AB"/></linearGradient>
    <linearGradient id="alu" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#E5E7EB"/><stop offset="0.5" stop-color="#CBD0D6"/><stop offset="1" stop-color="#A3AAB3"/></linearGradient>
    <linearGradient id="gloss" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFFFFF" stop-opacity="0.35"/><stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0"/></linearGradient>
    <linearGradient id="pumpBody" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#4B5563"/><stop offset="0.45" stop-color="#1F2937"/><stop offset="1" stop-color="#0B0F14"/></linearGradient>
    <linearGradient id="sludge" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#A16207" stop-opacity="0.55"/><stop offset="1" stop-color="#713F12" stop-opacity="0.85"/></linearGradient>
    <radialGradient id="redKnob" cx="0.4" cy="0.35" r="0.7"><stop offset="0" stop-color="#F87171"/><stop offset="0.6" stop-color="#DC2626"/><stop offset="1" stop-color="#7F1D1D"/></radialGradient>
    <pattern id="mesh" width="5" height="5" patternUnits="userSpaceOnUse"><rect width="5" height="5" fill="#D1D5DB"/><circle cx="2.5" cy="2.5" r="1.3" fill="#6B7280"/></pattern>
"""


def main(path):
    src = open(path, encoding="utf-8").read()
    i = src.index(START)
    m = END_RE.search(src, i)
    for fn in (column_a, column_b, column_c, column_d):
        fn()
    body = START + "\n  <!-- Generated by docs/circuits/gen_overall_layer2.py: realistic part models -->\n  " + \
        "\n  ".join(OUT) + "\n\n"
    out = src[:i] + body + src[m.start():]
    if 'id="pcbNavy"' not in out:
        out = re.sub(r"\n    <!-- Realistic part fills \(Layer 2\) -->.*?(?=  </defs>)", "\n", out, flags=re.S)
        out = out.replace("  </defs>", DEFS + "  </defs>", 1)
    open(path, "w", encoding="utf-8", newline="\n").write(out)


if __name__ == "__main__":
    main(sys.argv[1])
