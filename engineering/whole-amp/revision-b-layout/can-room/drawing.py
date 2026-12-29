"""Scaled top plan in native Power board coordinates. Text stays separate from dimensions."""
from html import escape
import math


def plan(data):
    t=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="159 30 80 67" width="1040" height="871" role="img" aria-labelledby="title desc">',
       '<title id="title">C29 and C30, with the rear cable trial</title>',
       '<desc id="desc">Plan from above Power. The front is up. Each drawing unit is one millimeter. Dashed orange rings protect the upper walls. Five Main lead centers overhang each can.</desc>',
       '<style>text{font-family:Arial,sans-serif;font-variant-numeric:tabular-nums;font-weight:600}rect,circle,line,path{stroke-linejoin:round}</style>',
       '<defs><clipPath id="work"><rect x="161.5" y="35.5" width="73.9" height="55"/></clipPath></defs>',
       '<rect x="159" y="30" width="80" height="67" fill="#f9fcff"/>']
    def text(x,y,val,h=1.26,color='#143854',angle=0,anchor='middle'):
        t.append(f'<text x="{x:g}" y="{y:g}" fill="{color}" font-size="{h}" text-anchor="{anchor}" transform="rotate({angle} {x:g} {y:g})">{escape(val)}</text>')
    def box(bounds,fill,stroke,w=.10,other=''):
        a,b,c,d=bounds
        t.append(f'<rect x="{a:.6f}" y="{b:.6f}" width="{c-a:.6f}" height="{d-b:.6f}" fill="{fill}" stroke="{stroke}" stroke-width="{w}" {other}/>')
    def circle(x,y,r,fill,stroke,w=.1,other=''):
        t.append(f'<circle cx="{x:.6f}" cy="{y:.6f}" r="{r:.6f}" fill="{fill}" stroke="{stroke}" stroke-width="{w}" {other}/>')
    def line(x,y,a,b,color='#20475d',w=.12,other=''):
        t.append(f'<line x1="{x}" y1="{y}" x2="{a}" y2="{b}" stroke="{color}" stroke-width="{w}" {other}/>')
    text(161.5,33.7,'POWER   /   C29 + C30',1.65,anchor='start')
    text(234.6,33.7,'Front ↑    ·    mm',1.32,anchor='end')
    box((161.5,35.5,235.4,90.5),'#ffffff','#94adbf')
    t.append('<g clip-path="url(#work)">')
    for x in range(165,235,5):line(x,35,x,91,'#d9e6ee',.055)
    for y in range(40,91,5):line(161,y,236,y,'#d9e6ee',.055)
    for ref,rect in data['boxes'].items():
        a,b,c,d=rect
        if ref in ('D510','D511','C28'):
            box(rect,'none','#859cb1',.09,'stroke-dasharray=".32 .25"')
        else:
            box(rect,'#e4edf5','#90a8bd')
            if ref in ('R40','R503','JC022'):continue
            x,y=(max(a,161.5)+c)/2,(max(b,35.5)+d)/2
            text(x,y+.42,ref,1.26,'#355470',-90 if c-a<d-b else 0)
    for ref,c in data['cans'].items():
        x,y=c['axis']
        circle(x,y,data['keep'],'#ffb778','#ba4e1d',.18,'fill-opacity=".18" stroke-dasharray=".66 .32"')
    for ref,c in data['cans'].items():
        x,y=c['axis']
        circle(x,y,data['radius'],'#cae4f1','#125773',.18)
        text(x,53.48,ref,2.02)
        text(x,71.16,'Ø23 max',1.19)
        for k in (-1,1):
            circle(x,y+k*5,1,'#fff','#194767',.12)
            text(x,y+k*5+.5,'+'if k<0 else '−',1.62)
        circle(x,y,c['cut_radius'],'#fff','#285073',.16,'stroke-dasharray=".4 .24"')
        text(x,y+.4,'Ø4',1.09)
        for u,v in c['main_leads'].values():
            circle(u,v,.37,'#743c98','#fff',.06)
    for k,rect in data['diodes'].items():
        a,b,c,d=rect
        x=(a+c)/2
        line(x,b-5.02,x,d+5.02,'#6e8495',.25)
        for v in [b-5.02,d+5.02]:circle(x,v,.52,'#fff','#647888')
        box(rect,'#9a3a35','#672932')
        text(x+.31,(b+d)/2,k,1.03,'#ffffff',-90)
    circle(*data['bias_center'],data['bias_radius'],'#e4edf5','#69889e')
    text(*[data['bias_center'][0],data['bias_center'][1]+.43],'C28',1.32)
    cable=data['cable']
    box(cable['projection'],'#b2e8ea','#147180',.1,'stroke-dasharray=".42 .2"')
    a,b=cable['x'];y=cable['y']
    line(a,y,b,y,'#197780',cable['cable_diameter'],'stroke-linecap="round"')
    text((a+b)/2,y+.45,'Ø6 cable trial   ·   y = %.2f'%y,1.4,'#ffffff')
    t.append('</g>')
    line(162,93.5,172,93.5,w=.26)
    for x in (162,167,172):line(x,92.95,x,94.05,w=.18)
    text(167,95.6,'10 mm',1.1)
    circle(178.8,93.55,.39,'#743c98','none')
    text(180,94,'Main lead',1.23,anchor='start')
    line(193,93.55,196.5,93.55,'#ba4e1d',.22,'stroke-dasharray=".66 .32"')
    text(197.5,94,'Upper reserve',1.23,anchor='start')
    box((217.4,92.8,219.1,94.3),'#e4edf5','#90a8bd')
    text(220,94,'Footprint box',1.23,anchor='start')
    return '\n'.join(t+['</svg>'])+'\n'
