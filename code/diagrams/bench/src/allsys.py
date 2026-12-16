import sys; sys.path.insert(0, ".")
from gen import T, WC, svgwrap, esc
O=[]
def blk(x,y,w,h,title,sub,lp,rp,fill='#f2f6f9',ink='#1b2530',dash=False):
    st=' stroke-dasharray="6 4"' if dash else ''
    O.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="#7b8b97"{st}/>')
    dark=fill=='#16324a'
    O.append(T(x+w/2,y+16,title,12,'middle',800,'#fff' if dark else ink))
    if sub: O.append(T(x+w/2,y+30,sub,10,'middle',500,'#b8cad8' if dark else '#5d6b77'))
    pts={}
    for n,py in lp:
        O.append(f'<rect x="{x-4}" y="{py-4}" width="8" height="8" rx="1" fill="#e9c46a"/>'); O.append(T(x+8,py+4,n,10,'start',700,'#fff' if dark else ink)); pts[n]=(x,py)
    for n,py in rp:
        O.append(f'<rect x="{x+w-4}" y="{py-4}" width="8" height="8" rx="1" fill="#e9c46a"/>'); O.append(T(x+w-8,py+4,n,10,'end',700,'#fff' if dark else ink)); pts[n]=(x+w,py)
    return pts
def ln(pts,c,w=2.4,dash=None):
    d='M'+' L'.join(f'{x} {y}' for x,y in pts); da=f' stroke-dasharray="{dash}"' if dash else ''
    O.append(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{w+3}" stroke-linejoin="round"/><path d="{d}" fill="none" stroke="{c}" stroke-width="{w}" stroke-linejoin="round"{da}/>')
def dot(x,y,c): O.append(f'<circle cx="{x}" cy="{y}" r="4" fill="{c}"/>')
def res(x1,x2,y,label,vert=False):
    if not vert:
        O.append(f'<rect x="{x1}" y="{y-6}" width="{x2-x1}" height="12" rx="3" fill="#d9c08a" stroke="#8a6d32"/>'); O.append(T((x1+x2)/2,y-10,label,10,'middle',700,'#5a4a20'))
    else:
        O.append(f'<rect x="{x1-6}" y="{y}" width="12" height="{x2}" rx="3" fill="#d9c08a" stroke="#8a6d32"/>'); O.append(T(x1+10,y+x2/2+4,label,10,'start',700,'#5a4a20'))
R,K,B,G,Y,P,OR=WC['red'],WC['black'],WC['blue'],WC['green'],WC['yellow'],WC['purple'],WC['orange']
# panel frames
for x,t in [(25,'Pump node · ESP32-C6'),(520,'Station 1 · weight'),(1010,'Station 2 · IR grading')]:
    O.append(f'<rect x="{x}" y="365" width="470" height="405" rx="10" fill="none" stroke="#c9bfa8" stroke-dasharray="7 5"/>'+T(x+456,386,t,13,'end',800,'#8d6e4a'))
# ---- top: laptop hub, USB-serial adapter, GSM
blk(500,70,200,160,'Laptop · hub','hub program · dashboard · log',[],[('USB 3',150)],'#16324a')
O.append(f'<rect x="601" y="226" width="8" height="8" fill="#e9c46a"/><rect x="661" y="226" width="8" height="8" fill="#e9c46a"/>'+T(605,218,'USB 1',10,'middle',700,'#fff')+T(665,218,'USB 2',10,'middle',700,'#fff'))
blk(780,70,120,160,'USB-serial','adapter · 3.3 V logic',[('USB',150)],[('TXD',110),('RXD',150),('GND',190)])
ln([(700,150),(780,150)],P,3.5); O.append(T(740,141,'USB',11,'middle',700,P))
gsm=blk(1180,80,170,150,'GSM M590E','2G SIM',[('RX',110),('TX',150),('GND',190)],[])
blk(1380,125,100,44,'12 V supply','',[],[])
ln([(1380,147),(1350,147)],OR,3); O.append(T(1365,140,'12 V',9,'middle',700,OR))
ln([(900,110),(1180,110)],B)
ln([(1180,150),(1060,150)],G); res(1020,1060,150,'R1 1 kΩ'); ln([(1020,150),(900,150)],G)
dot(970,150,G); res(970,28,156,'R2 2 kΩ',True); ln([(970,184),(970,190)],K)
ln([(900,190),(1180,190)],K); dot(970,190,K)
O.append(T(1020,250,'Skip R1, R2 if GSM TX ≤ 3.3 V',10,'middle',600,'#c1121f'))
ln([(500,150),(105,150),(105,400)],'#0a9396',2.4,'7 5')
O.append(T(300,142,'Wi-Fi (phone hotspot)',11,'middle',700,'#0a9396'))
ln([(605,234),(605,400)],P,3.5); ln([(665,234),(665,300),(1095,300),(1095,400)],P,3.5)
O.append(T(597,320,'USB',11,'end',700,P)); O.append(T(880,292,'USB',11,'middle',700,P))
# ---- panel A
esp=blk(40,400,130,330,'ESP32-C6','Super Mini',[],[('GPIO20',430),('5V',560),('GND',580),('GPIO3',610),('GPIO14',700)],'#16324a')
rl=blk(250,410,90,75,'Relay','',[('S',430),('5V',450),('G',470)],[('NO',430),('COM',450),('NC',470)])
pr=blk(250,660,110,60,'Level probe','',[('S2',680),('S1',700)],[])
pm=blk(380,400,90,40,'Pump','12 V DC',[('+',418)],[('−',425)])
st=blk(250,595,90,45,'STOP','tactile',[('1',610),('2',625)],[],'#fff1f0','#c1121f')
sp=blk(380,560,90,45,'12 V supply','',[],[('−',580)])
O.append(f'<rect x="396" y="556" width="8" height="8" fill="#e9c46a"/>'+T(408,572,'+',11,'start',800,OR))
ln([(170,430),(250,430)],Y)
ln([(170,560),(200,560)],R); ln([(200,450),(200,560)],R); ln([(200,450),(250,450)],R); dot(200,560,R); dot(200,450,R)
ln([(170,580),(215,580)],K); ln([(215,470),(215,680)],K); ln([(215,470),(250,470)],K); ln([(215,680),(250,680)],K)
for yy in (470,580,680): dot(215,yy,K)
ln([(170,700),(250,700)],G)
ln([(340,430),(355,430),(355,418),(380,418)],OR,3)
ln([(340,450),(365,450),(365,540),(400,540),(400,556)],OR,3)
ln([(170,610),(250,610)],B); ln([(215,625),(250,625)],K); dot(215,625,K)
ln([(470,425),(486,425),(486,580),(470,580)],K,3)
O.append(T(255,500,'NC: leave empty',9.5,'start',700,'#c1121f'))
O.append(T(250,750,'STOP is a program button: if the board hangs, pull the 12 V plug',10,'start',500,'#5d6b77'))
# ---- panel B
mg=blk(540,400,130,330,'Arduino Mega','Station 1',[],[('D2',420),('D3',440),('5V',460),('GND',480),('D4',560),('D5',620),('D8',680)],'#16324a')
hx=blk(740,400,100,95,'HX711','',[('DT',420),('SCK',440),('VCC',460),('GND',480)],[('E+',420),('E−',440),('A−',460),('A+',480)])
lc=blk(890,400,90,95,'Load cell','one bar',[('red',420),('blk',440),('wht',460),('grn',480)],[])
bt=blk(740,540,100,45,'Button','start / next',[('1',560),('2',575)],[])
ln([(670,420),(740,420)],B); ln([(670,440),(740,440)],P); ln([(670,460),(740,460)],R); ln([(670,480),(740,480)],K)
ln([(700,480),(700,705)],K); dot(700,480,K)
ln([(670,560),(740,560)],B)
ln([(700,575),(740,575)],K); dot(700,575,K)
ln([(670,620),(700,620)],'#6b7680'); dot(700,620,K); O.append(T(708,624,'D5 jumper = e-stop sense',10,'start',600,'#5d6b77'))
ln([(670,680),(730,680)],OR); res(730,770,680,'1 kΩ'); ln([(770,680),(800,680)],OR)
O.append(f'<polygon points="800,670 800,690 818,680" fill="#e63946"/><line x1="818" y1="670" x2="818" y2="690" stroke="#e63946" stroke-width="2.5"/>'+T(809,664,'LED',10,'middle',700,'#c1121f'))
ln([(818,680),(840,680),(840,705),(700,705)],K); dot(700,705,K)
for (a,c),yy in zip([('E+','red'),('E−','black'),('A−','white'),('A+','green')],(420,440,460,480)): ln([(840,yy),(890,yy)],WC[c])
O.append(T(545,750,'Power: USB from the laptop',10,'start',500,'#5d6b77'))
# ---- panel C
un=blk(1030,400,130,330,'Arduino Uno','Station 2',[],[('D2',430),('D3',500),('GND',560),('D9',660)],'#16324a')
h1=blk(1240,405,120,62,'HW-201 #1','A/B limit',[('OUT',430),('VCC',445),('GND',460)],[],'#e6f1fb')
h2=blk(1240,478,120,62,'HW-201 #2','B/C limit · later',[('OUT',500),('VCC',515),('GND',530)],[],'#e6f1fb',True)
sv=blk(1240,625,120,62,'SG90 servo','outlet A/B/C',[('+5V',645),('SIG',660),('GND',675)],[])
pb=blk(1170,712,140,44,'5 V power board','DC jack in',[],[],'#fdeeee','#c1121f')
ln([(1190,445),(1190,712)],R); ln([(1205,460),(1205,712)],K)
for yy,c,xx in [(445,R,1190),(515,R,1190),(645,R,1190),(460,K,1205),(530,K,1205),(675,K,1205)]:
    ln([(xx,yy),(1240,yy)],c); dot(xx,yy,c)
ln([(1160,430),(1240,430)],G); ln([(1160,500),(1240,500)],G,2.4,'5 3'); ln([(1160,660),(1240,660)],OR)
ln([(1160,560),(1205,560)],K); dot(1205,560,K)
O.append(T(1320,735,'470 µF across + / −',9.5,'start',700,'#1d3557'))
O.append(T(1035,750,'Uno: USB from the laptop',10,'start',500,'#5d6b77'))
# ---- legend
lg=[(R,'5 V'),(K,'ground'),(OR,'12 V pump / servo signal'),(B,'data'),(G,'sensor / serial'),(P,'USB'),('#0a9396','Wi-Fi')]
x=40
for c,t in lg:
    O.append(f'<line x1="{x}" y1="808" x2="{x+30}" y2="808" stroke="{c}" stroke-width="3"/>'+T(x+38,812,t,11,'start',600,'#1b2530')); x+=60+len(t)*6.5
O.append(T(40,840,'A dot means wires join. Wires that cross without a dot are not connected. Never join the Uno 5V pin to the servo supply, and never power the GSM from the laptop or the adapter.',11,'start',600,'#c1121f'))
svg=svgwrap(1500,860,'Combined circuit of the whole MineLoop bench: laptop hub with USB links to the Mega, the Uno and a USB-serial adapter for the GSM module; ESP32-C6 pump node with relay, e-stop, 12 V pump and level probe; Mega with HX711, load cell, button and LED; Uno with HW-201 IR sensors, servo and 5 V power board',''.join(O))
open('allsys.svg','w').write(svg)
