"""Render the checked boxes in rear and horizontal views. No manufacturing dimensions."""
from pathlib import Path
import json,sys
d=Path(__file__).resolve().parent/'evidence'
p=json.loads((d/'check.json').read_text())['parts']
s=['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="-15 -32 497 618">
<title>Horizontal supply trial in millimeters</title>
<style>text{font:10px system-ui;fill:#17364f}.head{font-weight:700;font-size:13px}.small{font-size:8px}</style>
<rect x="-15" y="-32" width="497" height="618" fill="#fff"/>
<text class="head" x="0" y="-12">Rear view · floor at Z 0 · 467 mm wide</text>
<rect width="467" height="380" fill="#eff4f9" stroke="#5f788b"/>
<circle cx="264" cy="190" r="128.4" stroke="#4a789b" fill="#dfedf9"/>
<text x="218" y="163">Ragin Cajun</text>
<text x="221" y="177">Ø 256.8 mm</text>
<text class="head" x="0" y="405">Floor plan · baffle at Y 0 · rear at Y 155</text>
<rect y="414" width="467" height="155" fill="#eff4f9" stroke="#5f788b"/>''']
def item(k,label='',color='#cad7e1',plan=False):
 x,y,z,r,t,h=p[k]
 a,b=(414+y,t-y)if plan else (380-h,h-z)
 s.append(f'<rect x="{x}" y="{a}" width="{r-x}" height="{b}" fill="{color}" stroke="#214462" stroke-width=".6"><title>{k} {p[k]}</title></rect>')
 if label:s.append(f'<text x="{(x+r)/2}" y="{a+b/2+3}" text-anchor="middle">{label}</text>')
for k,t in [('T1','T1'),('AUX','AUX'),('OT','OT'),('tray','Tray • 440 × 130 × 85'),('Mable',''),('canLow','Can 1'),('canHigh','Can 2'),('fuse','Bank')]:
 item(k,t)
s.append('<path d="M190.1 85 H337.9 A128.4 128.4 0 0 0 190.1 85" fill="#cf6239" fill-opacity=".59"/><text x="264" y="54" text-anchor="middle">Tray overlap</text>')
for k,t in [('T1','T1'),('Mable','Mable')]:item(k,t,plan=True)
for v in (False,True):
 for k,t,c in [('tank','Tank · OUT left','#9cd8d6'),('control','LRS-75-24','#82bdf5'),('ac','AC','#ffb583')]:item(k,t,c,v)
item('branch','Branch fuse','#f8c395')
item('guard','Terminals','#b8ccfa',True)
item('RCA','RCA travel','#c6eae8',True)
for k in ['feed','entry','left','bridge','right','tap']:item(k,'','#d98253')
item('dc','','#9375cc')
s.append('<text class="small" x="0" y="582">Views omit supports and some front blocks. Orange marks the AC path. Purple marks 24 V.</text></svg>')
dest=d/'model.svg'
data='\n'.join(s)+'\n'
if sys.argv[1:]==['--record']:dest.write_text(data)
assert dest.read_text()==data

