import sys; sys.path.insert(0,'.')
from gen import *
full_svg=full()
allsys_svg=open('allsys.svg').read()
build=[('Lay out the table','Bucket, feed jar on its stand, bag station, filtrate cup, servo and jars A/B/C in a line, left to right.'),
('Build the load-cell stand','Base board → load cell → top plate (bolt one end of the bar to each board, with spacers so it can bend) → gravel tray → bag.'),
('Wire each breadboard unplugged','One system at a time, following its plug list. Check every wire against the list before power.'),
('Power up one system at a time','Uno + servo first, then Mega + load cell, then NodeMCU + relay (pump unplugged), then the laptop + GSM.'),
('Connect the 12 V side last','12 V → e-stop → relay → pump. Press the e-stop and check the pump stops.'),
('Film each part as it works','Servo moving to A/B/C, load-cell reading, pump stopping at the level line, one test SMS.')]
nav=''.join(f'<a href="#{i}">{esc(t.split(" · ",1)[1].split(" (")[0] if " · " in t else t)}</a>' for i,t,*_ in sections)
secs=''.join(f'<section id="{i}"><h2>{esc(t)}</h2><p class="lede">{esc(note)}</p><figure class="plate">{s}</figure><h3>Plug list</h3>{plist(l)}</section>' for i,t,s,l,note in sections)
steps=''.join(f'<li><b>{esc(a)}</b><span>{esc(b)}</span></li>' for a,b in build)
page=f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MineLoop bench build sheets</title>
<meta name="claude:search" content="Bench build sheets for a sludge dewatering and water grading prototype. Shows the whole bench with the tank, feed jar, bag on a load cell and graded output jars, then a breadboard diagram and numbered plug list for each controller board. Looks like an engineering wiring sheet with wire colours and breadboard holes.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@100..125,400..800&display=swap" rel="stylesheet">
<style>
:root{{color-scheme:light dark;--bg:light-dark(#fff,#0e0e0e);--ink:light-dark(#111,#eee);--mute:light-dark(#555,#aaa);--line:light-dark(#ddd,#333);--red:#e4002b}}
:root[data-theme=light]{{color-scheme:light}}:root[data-theme=dark]{{color-scheme:dark}}
*{{box-sizing:border-box;min-width:0}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Archivo,Arial,sans-serif;overflow-x:clip}}
header,section{{max-width:1240px;margin:0 auto;padding:28px max(16px,4vw)}}
section{{border-top:4px solid var(--ink)}}
h1{{font-size:clamp(32px,5vw,52px);line-height:1.05;margin:0 0 10px;font-stretch:112%;font-weight:800}}
h2{{font-size:26px;line-height:1.1;margin:0 0 8px;font-stretch:112%}} h3{{font-size:17px;margin:18px 0 8px}}
.lede{{color:var(--mute);max-width:70ch;margin:0 0 14px}}
.scroll{{display:flex;gap:8px;overflow-x:auto;margin-top:16px}}.scroll a{{flex:none;color:var(--ink);text-decoration:none;border:2px solid var(--ink);padding:8px 14px;font-weight:700;font-size:14px}}
.scroll a:focus-visible,.scroll a:hover{{background:var(--red);border-color:var(--red);color:#fff;outline:none}}
.plate{{margin:0;background:#fff;border:1px solid var(--line);overflow-x:auto}}.d{{display:block;width:100%;min-width:680px;height:auto}}
.pl,.st{{list-style:none;margin:0;padding:0;max-width:900px}}.pl li,.st li{{display:grid;grid-template-columns:2.2em minmax(0,1fr);gap:10px;padding:7px 0;border-bottom:1px solid var(--line)}}
.pl b{{color:var(--red);font-size:18px}} .st li{{grid-template-columns:minmax(0,14em) minmax(0,1fr)}} .st b{{font-size:16px}}
.warn{{border-left:6px solid var(--red);padding:10px 14px;margin:14px 0 0;max-width:900px;background:light-dark(#fff3f4,#2a0d12)}}
@media(max-width:600px){{.st li{{grid-template-columns:minmax(0,1fr)}}}}
@media (prefers-reduced-motion:reduce){{*,*::before,*::after{{animation:none!important;transition:none!important}}}}
</style></head><body>
<header><h1>MineLoop bench build sheets</h1>
<p class="lede">The whole bench first: tank, feed jar, bag on the load cell and the three output jars, with every board that runs them. Then one breadboard sheet per board, each with a numbered plug list. The numbers on the wires match the list.</p>
<nav class="scroll"><a href="#full">Whole system</a><a href="#circuit">All circuits</a>{nav}<a href="#order">Build order</a></nav></header>
<section id="full"><h2>Whole system and water path</h2><p class="lede">Dashed blue lines show a board driving a part; dashed teal lines show a board measuring one. Sludge moves left to right along the bench.</p>
<figure class="plate">{full_svg}</figure>
<p class="warn"><b>Power:</b> laptop on its own charger · Mega, Uno and USB-serial adapter powered by USB from the laptop · NodeMCU on a USB phone charger · servo from the red 5 V power board · pump and GSM on the 12 V supply. Join all grounds except the 12 V pump circuit.</p></section>
<section id="circuit"><h2>All systems in one circuit diagram</h2><p class="lede">Every board, sensor and power source on one sheet, pin to pin. Use the breadboard sheets below for where each wire plugs in.</p><figure class="plate">{allsys_svg}</figure></section>
{secs}
<section id="order"><h2>Build order for today</h2><ol class="st">{steps}</ol>
<p class="warn"><b>Before any power:</b> check every wire against its plug list, keep 12 V off the breadboards, and never power the servo from the Uno or the GSM from the laptop or its adapter. Module pin orders vary: always follow the labels printed on your boards.</p></section>
</body></html>'''
open('mineloop_build_sheets.html','w').write(page)
print(len(page))
