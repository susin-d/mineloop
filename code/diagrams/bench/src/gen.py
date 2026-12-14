import html
P=16
WC={'red':'#d62828','black':'#222','blue':'#1d6fd8','yellow':'#e0a100','green':'#2a9d3f','orange':'#f08c00','brown':'#8b4513','purple':'#7b3fe4','white':'#9aa3ab','grey':'#6b7680'}
def esc(s): return html.escape(str(s))
def T(x,y,s,size=12,anchor='start',w=500,fill='currentColor'):
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{w}" text-anchor="{anchor}" fill="{fill}">{esc(s)}</text>'
class BB:
    def __init__(s,ox,oy,cols=30):
        s.ox,s.oy,s.cols=ox,oy,cols
        s.w=60+(cols-1)*P; s.h=280
    def hole(s,col,row):
        x=s.ox+30+(col-1)*P
        ry={'+T':16,'-T':32,'-B':248,'+B':264}
        if row in ry: return (x,s.oy+ry[row])
        i='abcdefghij'.index(row)
        y=s.oy+58+i*P if i<5 else s.oy+58+5*P+20+(i-5)*P
        return (x,y)
    def svg(s):
        o=[f'<rect x="{s.ox}" y="{s.oy}" width="{s.w}" height="{s.h}" rx="8" fill="#f3efe4" stroke="#c9bfa8"/>']
        for r,c in [('+T','#d62828'),('-T','#1d6fd8'),('-B','#1d6fd8'),('+B','#d62828')]:
            y=s.hole(1,r)[1]
            ly={'+T':y-8,'-T':y+8,'-B':y-8,'+B':y+8}[r]
            o.append(f'<line x1="{s.ox+14}" y1="{ly}" x2="{s.ox+s.w-14}" y2="{ly}" stroke="{c}" stroke-width="1.5"/>')
            o.append(T(s.ox+8,y+4,'+' if r[0]=='+' else '−',12,'middle',800,c))
            for col in range(1,s.cols+1):
                if (col-1)%6==5: continue
                x,yy=s.hole(col,r); o.append(f'<rect x="{x-2.5}" y="{yy-2.5}" width="5" height="5" fill="#8d8a80"/>')
        gy=s.oy+58+4*P+18
        o.append(f'<rect x="{s.ox+20}" y="{gy-6}" width="{s.w-40}" height="12" fill="#e4ddcb"/>')
        for col in range(1,s.cols+1):
            for r in 'abcdefghij':
                x,y=s.hole(col,r); o.append(f'<rect x="{x-2.5}" y="{y-2.5}" width="5" height="5" fill="#8d8a80"/>')
            if col%5==0 or col==1:
                x=s.hole(col,'a')[0]; o.append(T(x,s.hole(col,'a')[1]-9,col,9,'middle',600,'#7a7466'))
        for r in 'abcdefghij':
            x,y=s.hole(1,r); o.append(T(x-14,y+3,r,9,'middle',600,'#7a7466'))
        return ''.join(o)
def module(x,y,w,h,title,sub,pins,fill='#16324a',ink='#fff',sub_ink='#b8cad8',top=False):
    o=[f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{fill}"/>',T(x+12,y+(h-30 if top else 20),title,13,'start',700,ink)]
    if sub: o.append(T(x+12,y+(h-14 if top else 36),sub,10.5,'start',500,sub_ink))
    pts={}
    for name,dx in pins:
        px=x+dx
        if top:
            o.append(f'<rect x="{px-5}" y="{y-4}" width="10" height="10" rx="2" fill="#e9c46a"/>')
            o.append(T(px,y+22,name,10,'middle',700,ink)); pts[name]=(px,y-4)
        else:
            py=y+h
            o.append(f'<rect x="{px-5}" y="{py-6}" width="10" height="10" rx="2" fill="#e9c46a"/>')
            o.append(T(px,py-12,name,10,'middle',700,ink)); pts[name]=(px,py+4)
    return ''.join(o),pts
def wire(p1,p2,color,vy,num=None):
    c=WC.get(color,color)
    d=f'M{p1[0]} {p1[1]} L{p1[0]} {vy} L{p2[0]} {vy} L{p2[0]} {p2[1]}'
    o=f'<path d="{d}" fill="none" stroke="#fff" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"/><path d="{d}" fill="none" stroke="{c}" stroke-width="3.2" stroke-linejoin="round" stroke-linecap="round"/><circle cx="{p2[0]}" cy="{p2[1]}" r="3.4" fill="{c}" stroke="#fff" stroke-width="1"/>'
    if num is not None:
        bx=p2[0]+(10 if p2[0]>=p1[0] else -10); 
        o+=f'<circle cx="{p2[0]}" cy="{vy}" r="8" fill="#fff" stroke="{c}" stroke-width="1.5"/>'+T(p2[0],vy+3.5,num,9.5,'middle',800,'#111')
    return o
def jumper(h1,h2,color='green'):
    c=WC[color]; mx=(h1[0]+h2[0])/2; my=min(h1[1],h2[1])-10
    return f'<path d="M{h1[0]} {h1[1]} Q{mx} {my} {h2[0]} {h2[1]}" fill="none" stroke="{c}" stroke-width="3" stroke-linecap="round"/><circle cx="{h1[0]}" cy="{h1[1]}" r="3" fill="{c}"/><circle cx="{h2[0]}" cy="{h2[1]}" r="3" fill="{c}"/>'
def bridge(b,col,sign,dx):
    t=b.hole(col,sign+'T'); u=b.hole(col,sign+'B'); X=b.ox+b.w+dx; c=WC['red'] if sign=='+' else WC['blue']
    return f'<path d="M{t[0]} {t[1]} L{X} {t[1]} L{X} {u[1]} L{u[0]} {u[1]}" fill="none" stroke="{c}" stroke-width="3" stroke-linejoin="round"/><circle cx="{t[0]}" cy="{t[1]}" r="3" fill="{c}"/><circle cx="{u[0]}" cy="{u[1]}" r="3" fill="{c}"/>'
def gapj(b,col):
    return jumper(b.hole(col,'e'),b.hole(col,'f'),'green')
def resistor(h1,h2,label):
    x1,y1=h1;x2,y2=h2;mx=(x1+x2)/2;my=(y1+y2)/2
    import math
    ang=math.degrees(math.atan2(y2-y1,x2-x1))
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#777" stroke-width="2"/>'
            f'<g transform="translate({mx} {my}) rotate({ang})"><rect x="-13" y="-5" width="26" height="10" rx="4" fill="#d9c08a" stroke="#8a6d32"/><rect x="-7" y="-5" width="2.5" height="10" fill="#8b4513"/><rect x="-2" y="-5" width="2.5" height="10" fill="#222"/><rect x="3" y="-5" width="2.5" height="10" fill="#d62828"/></g>'
            +T(mx,min(y1,y2)-10 if abs(y1-y2)<4 else my,label,10,'middle',700,'#5a4a20'))
def svgwrap(w,h,label,body):
    return f'<svg class="d" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}" xmlns="http://www.w3.org/2000/svg" font-family="Archivo, Arial, sans-serif"><rect width="{w}" height="{h}" fill="#fff"/>{body}</svg>'

# ---------------- Station 2: Uno + servo + HW-201 IR sensor
def uno():
    b=BB(150,200); o=[b.svg()]
    m,pu=module(40,24,230,108,'Arduino Uno','Station 2 · USB to Pi',[('D2',30),('D3',80),('GND',140),('D9',200)]); o.append(m)
    m,ps=module(540,24,190,108,'SG90 servo','plug jumpers into its socket',[('SIG',40),('+5V',95),('GND',150)],'#eef2f5','#1b2530','#5d6b77'); o.append(m)
    m,pi=module(240,560,200,90,'HW-201 IR sensor #1','LEDs face each other across cup',[('OUT',30),('GND',90),('VCC',160)],'#e6f1fb','#0c447c','#185fa5',top=True); o.append(m)
    o.append(f'<rect x="470" y="560" width="200" height="90" rx="8" fill="none" stroke="#378ADD" stroke-dasharray="5 4"/>'+T(570,592,'Sensor #2 (when you have it)',11,'middle',700,'#185fa5')+T(570,610,'same wiring, OUT → Uno D3',10.5,'middle',500,'#185fa5')+T(570,626,'VCC/GND to the bottom rails',10.5,'middle',500,'#185fa5'))
    pmx=b.ox+18; o.append(f'<rect x="{pmx-26}" y="{b.oy-8}" width="70" height="{b.h+16}" rx="6" fill="#c1121f" opacity=".92"/>')
    for i,(t,sz) in enumerate([('5 V',13),('power',10),('board',10),('jumpers',9),('on 5V',9)]): o.append(T(pmx+9,b.oy+120+i*15,t,sz,'middle',800,'#fff'))
    o.append(T(pmx-34,b.oy+140,'DC jack',10,'end',700,'#c1121f'))
    h1=b.hole(9,'+T');h2=b.hole(10,'-T')
    o.append(f'<line x1="{h1[0]}" y1="{h1[1]}" x2="{h1[0]}" y2="{h1[1]-14}" stroke="#777" stroke-width="2"/><line x1="{h2[0]}" y1="{h2[1]}" x2="{h2[0]}" y2="{h1[1]-14}" stroke="#777" stroke-width="2"/><rect x="{h1[0]-7}" y="{h1[1]-36}" width="{h2[0]-h1[0]+14}" height="22" rx="6" fill="#1d3557"/><rect x="{h2[0]-1}" y="{h1[1]-36}" width="7" height="22" fill="#cfd8de"/>')
    o.append(T(h2[0]+14,h1[1]-26,'470 µF · stripe to −',10,'start',700,'#1d3557'))
    d=f'M{pu["D9"][0]} {pu["D9"][1]} L{pu["D9"][0]} 146 L{ps["SIG"][0]} 146 L{ps["SIG"][0]} {ps["SIG"][1]}'
    o.append(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="6"/><path d="{d}" fill="none" stroke="{WC["orange"]}" stroke-width="3.2" stroke-linejoin="round"/><circle cx="400" cy="146" r="8" fill="#fff" stroke="{WC["orange"]}" stroke-width="1.5"/>'+T(400,149.5,'1',9.5,'middle',800,'#111'))
    o.append(wire(pu['GND'],b.hole(7,'-T'),'black',170,2))
    o.append(wire(ps['+5V'],b.hole(20,'+T'),'red',166,3))
    o.append(wire(ps['GND'],b.hole(25,'-T'),'brown',182,4))
    o.append(wire(pi['VCC'],b.hole(14,'+B'),'red',520,5))
    o.append(wire(pi['GND'],b.hole(9,'-B'),'black',530,6))
    op=pi['OUT']; d2=pu['D2']
    dd=f'M{op[0]} {op[1]} L{op[0]} 510 L20 510 L20 152 L{d2[0]} 152 L{d2[0]} {d2[1]}'
    o.append(f'<path d="{dd}" fill="none" stroke="#fff" stroke-width="6"/><path d="{dd}" fill="none" stroke="{WC["green"]}" stroke-width="3.2" stroke-linejoin="round"/><circle cx="20" cy="330" r="8" fill="#fff" stroke="{WC["green"]}" stroke-width="1.5"/>'+T(20,333.5,'7',9.5,'middle',800,'#111'))
    return svgwrap(780,680,'Station 2 breadboard: power board on the rails, servo power from the rails, Uno D9 to the servo signal, HW-201 IR sensor powered from the bottom rails with OUT to Uno D2, common ground',''.join(o))
uno_list=[('1','Uno D9 → servo orange (signal), one jumper straight across'),('2','Uno GND → top − rail, column 7 (common ground)'),('3','Servo red (+5 V) → top + rail, column 20'),('4','Servo brown (GND) → top − rail, column 25'),('5','HW-201 VCC → bottom + rail, column 14'),('6','HW-201 GND → bottom − rail, column 9'),('7','HW-201 OUT → Uno D2'),('—','Second HW-201 later: VCC and GND to the bottom rails, OUT → Uno D3, then set TWO_SENSORS = true in uno_ir_grader.ino'),('—','470 µF capacitor: long leg in top + rail col 9, striped leg in top − rail col 10'),('—','Red 5 V power board pushed onto the left end of the rails with both jumpers on 5V, so it powers top and bottom rails'),('—','Bend the HW-201 IR LED and receiver to face each other across the clear cup; keep the cup in a dark box. Set the blue screw with a sample measured on the lab nephelometer.')]

# ---------------- Station 1: Mega + HX711 + 1 load cell
def mega():
    b=BB(120,240); o=[b.svg()]
    m,pm=module(40,24,420,110,'Arduino Mega 2560','Station 1 · USB to Pi',[('5V',40),('GND',90),('D2',150),('D3',200),('D4',255),('D5',310),('D8',370)]); o.append(m)
    hx=[('GND',5),('DT',6),('SCK',7),('VCC',8)]
    x1=b.hole(4,'f')[0]-6; x2=b.hole(9,'f')[0]+6; y1=b.hole(4,'f')[1]-6; y2=b.hole(4,'j')[1]+8
    o.append(f'<rect x="{x1}" y="{y1}" width="{x2-x1}" height="{y2-y1}" rx="4" fill="#2a7a3b"/>')
    o.append(T((x1+x2)/2,y2-12,'HX711',11,'middle',800,'#fff'))
    for i,(n,c) in enumerate(hx):
        x,y=b.hole(c,'e'); o.append(f'<rect x="{x-3}" y="{y-3}" width="6" height="6" fill="#e9c46a"/>'); o.append(T(x,y1+14+(i%2)*13,n,8.5,'middle',700,'#e9ffe9'))
    lx,ly=150,600
    o.append(f'<rect x="{lx}" y="{ly}" width="260" height="34" rx="4" fill="#b8c0c8" stroke="#7b8b97"/>'); o.append(T(lx+130,ly+22,'Load cell (one bar)',12,'middle',800,'#1b2530'))
    pads=[('E+','red'),('E−','black'),('A−','white'),('A+','green')]
    for i,(n,c) in enumerate(pads):
        px=x1+10+i*((x2-x1-20)/3); tx=lx+40+i*60; vy=ly-46+i*10
        o.append(f'<path d="M{px} {y2} L{px} {vy} L{tx} {vy} L{tx} {ly}" fill="none" stroke="{WC[c]}" stroke-width="3" stroke-linejoin="round"/>')
        o.append(T(tx,ly+52,n,10,'middle',800,WC[c] if c!='white' else '#6b7680')); o.append(T(tx,ly+65,c,9.5,'middle',600,'#5d6b77'))
    o.append(T(lx+275,ly+14,'solder or screw these 4 wires to the',10,'start',500,'#5d6b77'));o.append(T(lx+275,ly+27,'HX711 pads; check your cell’s label',10,'start',500,'#5d6b77'))
    o.append(wire(pm['5V'],b.hole(2,'+T'),'red',212,1))
    o.append(wire(pm['GND'],b.hole(3,'-T'),'black',201,2))
    o.append(jumper(b.hole(5,'a'),b.hole(5,'-T'))); o.append(jumper(b.hole(8,'a'),b.hole(8,'+T'),'red'))
    o.append(wire(pm['D2'],b.hole(6,'b'),'blue',190,3))
    o.append(wire(pm['D3'],b.hole(7,'c'),'purple',179,4))
    bx1,by1=b.hole(14,'e');bx2,by2=b.hole(16,'f')
    o.append(f'<rect x="{bx1-6}" y="{by1-6}" width="{bx2-bx1+12}" height="{by2-by1+12}" rx="3" fill="#333"/><circle cx="{(bx1+bx2)/2}" cy="{(by1+by2)/2}" r="7" fill="#888"/>')
    o.append(T((bx1+bx2)/2,by2+24,'button',10,'middle',700,'#333'))
    o.append(wire(pm['D4'],b.hole(14,'a'),'blue',168,5))
    o.append(jumper(b.hole(16,'a'),b.hole(17,'-T')))
    o.append(wire(pm['D5'],b.hole(20,'-T'),'grey',157,6))
    o.append(wire(pm['D8'],b.hole(23,'a'),'orange',146,7))
    o.append(resistor(b.hole(23,'c'),b.hole(27,'c'),'1 kΩ'))
    lx1,ly1=b.hole(27,'e');lx2,_=b.hole(28,'e')
    o.append(f'<line x1="{lx1}" y1="{ly1}" x2="{lx1}" y2="{ly1-12}" stroke="#777" stroke-width="2"/><line x1="{lx2}" y1="{ly1}" x2="{lx2}" y2="{ly1-12}" stroke="#777" stroke-width="2"/><circle cx="{(lx1+lx2)/2}" cy="{ly1-18}" r="9" fill="#e63946"/>')
    o.append(f'<line class="x" x1="{lx2+10}" y1="{ly1-18}" x2="{b.ox+b.w+8}" y2="{ly1-18}" stroke="#c1121f" stroke-dasharray="3 3"/>'+T(b.ox+b.w+12,ly1-14,'red LED: long leg col 27',10,'start',700,'#c1121f'))
    o.append(jumper(b.hole(28,'a'),b.hole(29,'-T')))
    return svgwrap(840,690,'Station 1 breadboard: HX711 on the board, one load cell, button, e-stop jumper and alarm LED wired to the Mega',''.join(o))
mega_list=[('1','Mega 5V → top + rail, column 2'),('2','Mega GND → top − rail, column 3'),('—','HX711 header pins in row e: GND col 5, DT col 6, SCK col 7, VCC col 8 (read your board’s labels; put each pin in its own column)'),('—','Jumper 5a → top − rail (HX711 GND); jumper 8a → top + rail (HX711 VCC)'),('3','Mega D2 → hole 6b (HX711 DT)'),('4','Mega D3 → hole 7c (HX711 SCK)'),('—','Load cell to HX711 pads: red E+, black E−, white A−, green A+'),('—','Push button across the centre gap: legs at 14e, 16e, 14f, 16f'),('5','Mega D4 → hole 14a; jumper 16a → top − rail'),('6','Mega D5 → top − rail (stands in for the e-stop sense contact for now)'),('7','Mega D8 → hole 23a; 1 kΩ resistor from 23c to 27c'),('—','Red LED: long leg 27e, short leg 28e; jumper 28a → top − rail')]

# ---------------- NodeMCU pit node
def node():
    b=BB(110,170); o=[b.svg()]
    m,pn=module(30,20,250,110,'NodeMCU (ESP8266)','Pump node · USB charger',[('VIN',40),('G',90),('D1',145),('D2',200)]); o.append(m)
    m,pr=module(120,520,210,90,'Relay module','5V · S · G  |  COM · NO · NC',[('5V',40),('G',95),('S',170)],'#eef2f5','#1b2530','#5d6b77',top=True); o.append(m)
    m,pp=module(400,520,200,90,'Level probe','2 screws in the feed jar',[('S1',60),('S2',150)],'#eef2f5','#1b2530','#5d6b77',top=True); o.append(m)
    o.append(wire(pn['VIN'],b.hole(2,'+T'),'red',176,1))
    o.append(wire(pn['G'],b.hole(3,'-T'),'black',164,2))
    o.append(wire(pn['D1'],b.hole(11,'a'),'yellow',152,3))
    o.append(wire(pn['D2'],b.hole(21,'a'),'green',140,4))
    o.append(gapj(b,11)); o.append(gapj(b,21))
    o.append(bridge(b,29,'+',14)); o.append(bridge(b,28,'-',8))
    o.append(wire(pr['5V'],b.hole(7,'+B'),'red',466,5))
    o.append(wire(pr['G'],b.hole(9,'-B'),'black',478,6))
    o.append(wire(pr['S'],b.hole(11,'j'),'yellow',490,7))
    o.append(wire(pp['S1'],b.hole(21,'j'),'green',478,8))
    o.append(wire(pp['S2'],b.hole(25,'-B'),'black',490,9))
    y=680
    o.append(T(40,y-30,'12 V pump circuit · NOT on the breadboard (relay screw terminals)',13,'start',800,'#c1121f'))
    boxes=[(40,'12 V supply +'),(190,'E-stop (NC)'),(340,'Relay COM'),(490,'Relay NO'),(640,'Pump +')]
    for i,(x,t) in enumerate(boxes):
        fill='#fff1f0' if 'E-stop' in t else '#f2f6f9'
        o.append(f'<rect x="{x}" y="{y-14}" width="112" height="36" rx="6" fill="{fill}" stroke="#7b8b97"/>'+T(x+56,y+8,t,11,'middle',700,'#1b2530'))
        if i<len(boxes)-1: o.append(f'<line x1="{x+112}" y1="{y+4}" x2="{boxes[i+1][0]}" y2="{y+4}" stroke="#f08c00" stroke-width="3"/>')
    o.append(T(40,y+48,'Pump − goes straight back to 12 V supply −. Use NO, not NC: with NC the pump would run whenever the relay is off.',11,'start',500,'#5d6b77'))
    return svgwrap(780,750,'NodeMCU pump node breadboard: NodeMCU above, relay and level probe below, jumpers across the centre gap, rails bridged; 12 V pump circuit kept off the breadboard',''.join(o))
node_list=[('1','NodeMCU VIN → top + rail, column 2'),('2','NodeMCU G → top − rail, column 3'),('3','NodeMCU D1 → hole 11a'),('4','NodeMCU D2 → hole 21a'),('—','Green jumpers across the centre gap: 11e → 11f and 21e → 21f'),('—','Rail bridges on the right: top + → bottom + (col 29), top − → bottom − (col 28)'),('5','Relay 5V → bottom + rail, column 7'),('6','Relay G → bottom − rail, column 9'),('7','Relay S → hole 11j (joins D1)'),('8','Probe screw 1 → hole 21j (joins D2)'),('9','Probe screw 2 → bottom − rail, column 25'),('—','12 V side, off the board: 12 V + → e-stop (NC) → relay COM; relay NO → pump +; pump − → 12 V −. Leave NC empty.')]

# ---------------- ESP32 pump node
def esp():
    b=BB(110,210); o=[b.svg()]
    m,pn=module(30,20,260,110,'ESP32-C6 Super Mini','Pump node · USB-C charger',[('5V',30),('GND',80),('GPIO20',135),('GPIO14',185),('GPIO3',235)]); o.append(m)
    m,pr=module(120,560,210,90,'Relay module','5V · S · G  |  COM · NO · NC',[('5V',40),('G',95),('S',170)],'#eef2f5','#1b2530','#5d6b77',top=True); o.append(m)
    m,pp=module(400,560,200,90,'Level probe','2 screws in the feed jar',[('S1',60),('S2',150)],'#eef2f5','#1b2530','#5d6b77',top=True); o.append(m)
    o.append(wire(pn['5V'],b.hole(2,'+T'),'red',194,1))
    o.append(wire(pn['GND'],b.hole(3,'-T'),'black',182,2))
    o.append(wire(pn['GPIO20'],b.hole(11,'a'),'yellow',170,3))
    o.append(wire(pn['GPIO14'],b.hole(21,'a'),'green',158,4))
    o.append(wire(pn['GPIO3'],b.hole(26,'a'),'blue',146,10))
    bx1,by1=b.hole(26,'e');bx2,by2=b.hole(28,'f')
    o.append(f'<rect x="{bx1-6}" y="{by1-6}" width="{bx2-bx1+12}" height="{by2-by1+12}" rx="3" fill="#c1121f"/><circle cx="{(bx1+bx2)/2}" cy="{(by1+by2)/2}" r="7" fill="#7a0c14"/>')
    o.append(T((bx1+bx2)/2,by2+24,'STOP',11,'middle',800,'#c1121f'))
    o.append(jumper(b.hole(28,'a'),b.hole(27,'-T')))
    o.append(gapj(b,11)); o.append(gapj(b,21))
    o.append(bridge(b,29,'+',14)); o.append(bridge(b,28,'-',8))
    o.append(wire(pr['5V'],b.hole(7,'+B'),'red',506,5))
    o.append(wire(pr['G'],b.hole(9,'-B'),'black',518,6))
    o.append(wire(pr['S'],b.hole(11,'j'),'yellow',530,7))
    o.append(wire(pp['S1'],b.hole(21,'j'),'green',518,8))
    o.append(wire(pp['S2'],b.hole(25,'-B'),'black',530,9))
    y=720
    o.append(T(40,y-30,'12 V pump circuit · NOT on the breadboard (relay screw terminals)',13,'start',800,'#c1121f'))
    boxes=[(40,'12 V supply +'),(240,'Relay COM'),(440,'Relay NO'),(640,'Pump +')]
    for i,(x,t) in enumerate(boxes):
        o.append(f'<rect x="{x}" y="{y-14}" width="112" height="36" rx="6" fill="#f2f6f9" stroke="#7b8b97"/>'+T(x+56,y+8,t,11,'middle',700,'#1b2530'))
        if i<len(boxes)-1: o.append(f'<line x1="{x+112}" y1="{y+4}" x2="{boxes[i+1][0]}" y2="{y+4}" stroke="#f08c00" stroke-width="3"/>')
    o.append(T(40,y+48,'Pump − goes straight back to 12 V supply −. Leave NC empty. STOP is a program button: if the board hangs, pull the 12 V plug.',11,'start',500,'#5d6b77'))
    return svgwrap(780,790,'ESP32-C6 Super Mini pump node breadboard: board above, relay and level probe below, GPIO20 to relay S, GPIO14 to the level probe, GPIO3 to a STOP button; 12 V pump circuit kept off the breadboard',''.join(o))
esp_list=[('1','Super Mini 5V (from its USB-C) → top + rail, column 2'),('2','Super Mini GND → top − rail, column 3'),('3','Super Mini GPIO20 → hole 11a (switches the relay)'),('4','Super Mini GPIO14 → hole 21a (reads the level probe)'),('10','Super Mini GPIO3 → hole 26a (STOP button)'),('—','STOP tactile switch across the centre gap: legs at 26e, 28e, 26f, 28f; jumper 28a → top − rail'),('—','Green jumpers across the centre gap: 11e → 11f and 21e → 21f'),('—','Rail bridges on the right: top + → bottom + (col 29), top − → bottom − (col 28)'),('5','Relay 5V → bottom + rail, column 7'),('6','Relay G → bottom − rail, column 9'),('7','Relay S → hole 11j (joins GPIO20)'),('8','Probe screw 1 → hole 21j (joins GPIO14)'),('9','Probe screw 2 → bottom − rail, column 25'),('—','12 V side, off the board: 12 V + → relay COM; relay NO → pump +; pump − → 12 V −. Leave NC empty.'),('—','STOP works through the program. If the board ever hangs, pull the 12 V plug. A 3 A+ rocker switch in the 12 V + wire can be added later as a hardware stop.')]

# ---------------- Pi + GSM
def pi():
    b=BB(110,170); o=[b.svg()]
    m,pg=module(30,20,280,110,'Raspberry Pi 3 · GPIO','female jumpers on the header',[('Pin 6 GND',50),('Pin 8 TXD',140),('Pin 10 RXD',230)]); o.append(m)
    m,pm=module(380,520,240,90,'GSM module (M590E)','own 12 V DC jack · 2G SIM',[('RX',40),('TX',110),('GND',180)],'#eef2f5','#1b2530','#5d6b77',top=True); o.append(m)
    o.append(wire(pg['Pin 6 GND'],b.hole(3,'-T'),'black',164,1))
    o.append(wire(pg['Pin 8 TXD'],b.hole(8,'a'),'blue',152,2))
    o.append(wire(pg['Pin 10 RXD'],b.hole(17,'a'),'green',140,3))
    o.append(gapj(b,8)); o.append(gapj(b,13))
    o.append(wire(pm['TX'],b.hole(13,'j'),'green',466,4))
    o.append(wire(pm['RX'],b.hole(8,'j'),'blue',478,5))
    o.append(wire(pm['GND'],b.hole(27,'-B'),'black',490,6))
    o.append(bridge(b,28,'-',10))
    o.append(resistor(b.hole(13,'c'),b.hole(17,'c'),'R1 1 kΩ'))
    o.append(resistor(b.hole(17,'d'),b.hole(21,'d'),''))
    o.append(resistor(b.hole(21,'b'),b.hole(23,'-T'),''))
    y=650
    o.append(T(40,y,'Pi USB 1 → Arduino Mega, USB 2 → Arduino Uno. Pi power: its own 5 V 3 A adapter.',12,'start',600,'#1b2530'))
    o.append(T(40,y+20,'GSM power: 12 V from its DC jack, never from the Pi.',12,'start',600,'#c1121f'))
    o.append(T(40,y+60,'R2 = two 1 kΩ in series: 17d → 21d, then 21b → top − rail.',12,'start',600,'#5a4a20'));o.append(T(40,y+40,'If GSM TX measures 3.3 V or less, leave out R1 and R2 and jumper column 13 to column 17.',12,'start',600,'#c1121f'))
    return svgwrap(780,730,'Raspberry Pi and GSM breadboard: shared ground, Pi TXD to GSM RX, GSM TX through a 1k/2k divider to Pi RXD',''.join(o))
pi_list=[('1','Pi pin 6 (GND) → top − rail, column 3'),('2','Pi pin 8 (TXD) → hole 8a'),('3','Pi pin 10 (RXD) → hole 17a'),('—','Green jumpers across the centre gap: 8e → 8f and 13e → 13f'),('4','GSM TX → hole 13j'),('5','GSM RX → hole 8j (joins Pi TXD)'),('6','GSM GND → bottom − rail, column 27; bridge top − to bottom − at column 28'),('—','R1 1 kΩ from 13c to 17c'),('—','R2 = two 1 kΩ in series: 17d → 21d, then 21b → top − rail'),('—','Skip R1 and R2 if GSM TX is 3.3 V or less: jumper column 13 to column 17'),('—','USB 1 → Mega, USB 2 → Uno; Pi on its own 5 V 3 A adapter')]

# ---------------- full system
def full():
    o=[]
    W=1200
    def box(x,y,w,h,t,s,dark=True):
        f='#16324a' if dark else '#f2f6f9'; ink='#fff' if dark else '#1b2530'; si='#b8cad8' if dark else '#5d6b77'
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="{f}" stroke="{"none" if dark else "#7b8b97"}"/>'+T(x+w/2,y+22,t,13,'middle',800,ink)+T(x+w/2,y+40,s,10.5,'middle',500,si)
    o.append(box(60,40,170,56,'Laptop','dashboard in browser',False))
    o.append(box(510,30,200,70,'Raspberry Pi 3 · hub','batch · log · dashboard'))
    o.append(box(960,40,180,56,'GSM module','SMS alerts · 12 V',False))
    o.append(f'<line x1="230" y1="68" x2="510" y2="68" stroke="#0a9396" stroke-width="2.4" stroke-dasharray="7 5"/>'+T(370,60,'Wi-Fi (phone hotspot)',11,'middle',700,'#0a9396'))
    o.append(f'<line x1="710" y1="68" x2="960" y2="68" stroke="#1d6fd8" stroke-width="2.4"/>'+T(835,60,'UART · pins 8, 10, 6',11,'middle',700,'#1d6fd8'))
    o.append(box(200,170,190,56,'ESP32-C6 Super Mini','pump node'))
    o.append(box(505,170,190,56,'Arduino Mega','Station 1 · weight'))
    o.append(box(820,170,190,56,'Arduino Uno','Station 2 · IR grading'))
    o.append(f'<path d="M560 100 L560 135 L295 135 L295 170" fill="none" stroke="#0a9396" stroke-width="2.4" stroke-dasharray="7 5"/>'+T(420,128,'Wi-Fi',11,'middle',700,'#0a9396'))
    o.append(f'<line x1="600" y1="100" x2="600" y2="170" stroke="#7b3fe4" stroke-width="3"/>'+T(608,145,'USB',11,'start',700,'#7b3fe4'))
    o.append(f'<path d="M660 100 L660 135 L915 135 L915 170" fill="none" stroke="#7b3fe4" stroke-width="3"/>'+T(790,128,'USB',11,'middle',700,'#7b3fe4'))
    # bench
    floor=690
    o.append(f'<rect x="30" y="300" width="1140" height="{floor-300+60}" rx="14" fill="#fbf8f3" stroke="#e3d9c9"/>'+T(50,324,'The bench · sludge in on the left, graded water out on the right',13,'start',800,'#8d6e4a'))
    o.append(f'<line x1="40" y1="{floor}" x2="1160" y2="{floor}" stroke="#8d6e4a" stroke-width="3"/>')
    # bucket
    o.append(f'<path d="M60 500 L80 {floor} L190 {floor} L210 500 Z" fill="#fff" stroke="#6b5a45" stroke-width="2"/><path d="M68 560 L84 {floor-2} L186 {floor-2} L202 560 Z" fill="#a98458"/>')
    o.append(f'<rect x="140" y="{floor-44}" width="40" height="34" rx="4" fill="#3a4a58"/>'+T(160,floor-23,'pump',10,'middle',700,'#fff'))
    o.append(T(108,486,'Sludge bucket',12,'middle',800,'#1b2530'))
    # hose to feed jar
    o.append(f'<path d="M160 {floor-44} L160 420 L300 420 L300 440" fill="none" stroke="#6b5a45" stroke-width="6" stroke-linejoin="round"/>')
    o.append(f'<rect x="208" y="409" width="40" height="22" rx="4" fill="#2a9d8f"/><polygon points="220,414 220,426 236,420" fill="#fff"/>'+T(228,400,'one-way valve',10,'middle',800,'#2a9d8f'))
    # feed jar on stand
    o.append(f'<rect x="250" y="440" width="110" height="130" rx="10" fill="#e8f1f8" stroke="#6b7680" stroke-width="2"/><rect x="252" y="490" width="106" height="78" fill="#c9a77c"/>')
    o.append(f'<line x1="244" y1="470" x2="366" y2="470" stroke="#c1121f" stroke-dasharray="5 4" stroke-width="1.5"/>'+T(244,465,'level line',9.5,'end',700,'#c1121f'))
    o.append(f'<line x1="300" y1="440" x2="300" y2="470" stroke="#555" stroke-width="2"/><line x1="315" y1="440" x2="315" y2="470" stroke="#555" stroke-width="2"/>'+T(372,452,'probe screws',9.5,'start',700,'#555'))
    o.append(f'<line x1="265" y1="570" x2="265" y2="{floor}" stroke="#6b7680" stroke-width="4"/><line x1="345" y1="570" x2="345" y2="{floor}" stroke="#6b7680" stroke-width="4"/>')
    o.append(T(305,592,'Feed jar',12,'middle',800,'#1b2530'));o.append(T(305,607,'+ alum dose',10,'middle',600,'#5d6b77'))
    o.append(f'<path d="M360 555 L410 555 L410 585" fill="none" stroke="#6b5a45" stroke-width="5" stroke-linejoin="round"/><rect x="398" y="548" width="16" height="14" rx="2" fill="#333"/>'+T(406,540,'tap',9.5,'middle',700,'#333'))
    # bag station
    o.append(f'<rect x="390" y="{floor-24}" width="250" height="14" rx="2" fill="#a0896a"/>')
    o.append(f'<rect x="465" y="{floor-48}" width="100" height="24" rx="3" fill="#b8c0c8" stroke="#6b7680"/>'+T(515,floor-31,'load cell',10,'middle',800,'#1b2530'))
    o.append(f'<rect x="390" y="{floor-62}" width="250" height="14" rx="2" fill="#a0896a"/>')
    o.append(f'<rect x="400" y="{floor-92}" width="230" height="30" rx="4" fill="#d9d4c7" stroke="#8d8578"/>')
    for i in range(14): o.append(f'<circle cx="{410+i*16}" cy="{floor-72}" r="4" fill="#9a9384"/>')
    o.append(f'<path d="M420 {floor-92} Q420 {floor-150} 515 {floor-152} Q610 {floor-150} 610 {floor-92} Z" fill="#cfe0ea" stroke="#4d7d99" stroke-width="2"/>')
    o.append(T(515,floor-118,'Geotube bag',12,'middle',800,'#1b2530'))

    # drip to cup
    o.append(f'<path d="M630 {floor-80} L700 {floor-80} L700 {floor-120}" fill="none" stroke="#6b5a45" stroke-width="4" stroke-linejoin="round"/>')
    o.append(f'<rect x="680" y="{floor-170}" width="60" height="50" rx="4" fill="#e8f1f8" stroke="#6b7680" stroke-width="2"/><rect x="682" y="{floor-145}" width="56" height="23" fill="#d6c7a6"/>')
    o.append(f'<line x1="710" y1="{floor-120}" x2="710" y2="{floor}" stroke="#6b7680" stroke-width="4"/>')
    o.append(T(710,floor-178,'IR sensor cup',12,'middle',800,'#1b2530'));o.append(f'<rect x="668" y="{floor-158}" width="10" height="8" rx="4" fill="#eee" stroke="#777"/><rect x="742" y="{floor-158}" width="10" height="8" rx="4" fill="#222"/><line x1="679" y1="{floor-154}" x2="741" y2="{floor-154}" stroke="#EF9F27" stroke-width="1.5" stroke-dasharray="4 3"/>')
    o.append(T(760,floor-140,'HW-201 IR sensor:',10,'start',700,'#c1121f'));o.append(T(760,floor-126,'clear / cloudy',10,'start',700,'#c1121f'))
    # outlet tube + servo
    o.append(f'<path d="M740 {floor-160} L880 {floor-160} L905 {floor-130}" fill="none" stroke="#6b5a45" stroke-width="5" stroke-linejoin="round"/>')
    o.append(f'<rect x="860" y="{floor-186}" width="40" height="22" rx="3" fill="#1d6fd8"/>'+T(880,floor-171,'servo',9.5,'middle',700,'#fff'))
    jars=[('A','#2a9d8f'),('B','#e0a100'),('C','#d9441f')]
    for i,(n,c) in enumerate(jars):
        x=870+i*95
        o.append(f'<rect x="{x}" y="{floor-90}" width="75" height="90" rx="6" fill="#fff" stroke="{c}" stroke-width="3"/>'+T(x+37,floor-38,'Jar '+n,14,'middle',800,c))
    o.append(T(1012,floor-110,'outlet swings over A / B / C',10,'middle',700,'#5d6b77'))
    # flow arrows
    o.append(T(515,floor+20,'bag station, top to bottom: bag · gravel tray · top plate · load cell · base board',11,'middle',700,'#6b6253'));o.append(T(515,floor+38,'water path: bucket → one-way valve → feed jar → bag → IR sensor cup → jar A, B or C',11,'middle',700,'#8d6e4a'))
    # control links
    def dl(x1,y1,x2,y2,c='#1d6fd8'): return f'<path d="M{x1} {y1} L{x1} {(y1+y2)/2} L{x2} {(y1+y2)/2} L{x2} {y2}" fill="none" stroke="{c}" stroke-width="2" stroke-dasharray="3 4"/>'
    o.append(dl(250,226,105,374)); o.append(dl(320,226,310,440,'#2a9d8f'))
    o.append(dl(600,226,515,floor-48,'#2a9d8f')); o.append(dl(915,226,880,floor-186));o.append(dl(860,226,750,floor-158,'#2a9d8f'))
    o.append(f'<rect x="40" y="330" width="130" height="44" rx="6" fill="#fff1f0" stroke="#c1121f"/>'+T(105,349,'12 V → relay → pump',11,'middle',800,'#c1121f')+T(105,364,'STOP button on ESP32',10,'middle',600,'#5d6b77'))
    o.append(f'<line x1="1035" y1="370" x2="1065" y2="370" stroke="#1d6fd8" stroke-width="2" stroke-dasharray="3 4"/>'+T(1072,374,'drives',11,'start',600,'#1b2530'))
    o.append(f'<line x1="1035" y1="390" x2="1065" y2="390" stroke="#2a9d8f" stroke-width="2" stroke-dasharray="3 4"/>'+T(1072,394,'measures',11,'start',600,'#1b2530'))
    return svgwrap(W,760,'Full MineLoop bench: Pi hub with laptop, GSM, NodeMCU, Mega and Uno above; below, sludge bucket and pump feed the feed jar with level probe, which taps into the geotube bag on a gravel tray over one load cell; filtrate drips to a cup, then the servo outlet sends it to jar A, B or C',''.join(o))

def plist(items):
    return '<ol class="pl">'+''.join(f'<li><b>{esc(n)}</b><span>{esc(t)}</span></li>' for n,t in items)+'</ol>'
sections=[
 ('pi','1 · Raspberry Pi hub + GSM',pi(),pi_list,'The Pi talks to the GSM module over its serial pins. The breadboard holds the shared ground and the resistor divider that protects the Pi.'),
 ('node','2 · NodeMCU pump node',node(),node_list,'The breadboard only shares 5 V and ground. Keep all 12 V pump wiring on the relay’s screw terminals.'),
 ('esp','2b · ESP32-C6 Super Mini pump node (in place of the NodeMCU)',esp(),esp_list,'Same job as the NodeMCU sheet: switch the pump relay and read the level probe. Uses GPIO20 (relay), GPIO14 (level probe) and GPIO3 (STOP button); avoid GPIO 4, 5, 8, 9 and 15 (boot pins, and 8 and 15 drive the onboard LEDs) and GPIO 12 and 13 (USB).'),
 ('mega','3 · Station 1 · Arduino Mega + load cell',mega(),mega_list,'The HX711 sits on the board; the single load cell under the tray connects to its pads.'),
 ('uno','4 · Station 2 · Arduino Uno + servo + IR turbidity sensor',uno(),uno_list,'The red power board feeds the servo and the IR sensor through the rails. The HW-201 tells clear from cloudy water at the level its blue screw is set to; the Uno moves the outlet to A or C (A, B or C with two sensors). Program: uno_ir_grader.ino.'),
]
