"""Preserve the verified breaker feed and route only the western high voltage and heater reference groups."""
import re,sys
from pathlib import Path
from collections import defaultdict
import sexpdata as sx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"power-fit"))
from fit_native import Copper,one,children,footprint
from place import placements,where,r,A,B,PAIR,HEADER,MID,LADDER,FRONT,REAR,RIGHT,LOW,CT,HEAT

# Deltas preserve the original 45-degree entries for either trial.
df=FRONT-13.50
dr=REAR-50.08
dj=RIGHT-77.84
dl=LOW-93.76

def contacts(raw):
    nodes=defaultdict(list)
    for k,at in placements().items():
        for pad in children(sx.loads(footprint(raw,k)),'pad'):
            if not pad[1]: continue
            xy=where(at,one(pad,'at')[1:3])
            nodes[one(pad,'net')[1]].append(xy)
    return {net: sorted(v) for net,v in nodes.items()}

def take(c,nodes):
    for (net,layer,a),pairs in c.sections.items():
        if net not in nodes or net=="HV_MID_B":continue
        for old,b in pairs:
            if net=='GND':
                if min(a[0],b[0])>=177.875 and not (224.875 in (a[0],b[0]) and max(a[1],b[1])>=87):
                    continue
            if net=='B_RAW' and min(a[0],b[0])>=171: continue
            if net=='B_SCREEN' and min(a[0],b[0])>=167:continue
            c.drop(net,layer.split('.')[0],(*a,*b))
    dead=[]
    for x in re.findall(r'\n\t\(via\b.+?\n\t\)',c.board,re.S):
        if one(sx.loads(x),'net')[1] in ['B_EARLY','B_PRE']:
            dead.append(x)
    assert len(dead)==4
    for v in dead:c.board=c.board.replace(v,"",1)

def route(c,name,layer,w,*points):
    c.add(name,layer,w,*[(r(x),r(y)) for x,y in points])

def resistors(c,n):
    for net,pts in n.items():
        if net.startswith(('HTR_', 'MID_', 'BLEED_')) or '/EARLY_' in net:
            assert len(pts)==2
            route(c,net,'F',0.5,*pts)
    for x in (A,B):
        for y in [MID,*LADDER]:
            route(c,'HREF','F',.8,(x+PAIR+10.16,y),(x+2*PAIR,y))
        route(c,'HREF','In5',.8,(x+2*PAIR,87.05),*((x+2*PAIR,y) for y in [MID,*LADDER]))
    route(c,'HREF','In5',.8,(A+2*PAIR,87.05),(B+2*PAIR,87.05))
    for net,layer,u,t in [('PRE_HEAT_A','In4',A,HEAT),('PRE_HEAT_B','In3',B,HEAT-7.62)]:
        end=u+PAIR*3+10.16
        route(c,net,layer,1.6,(u,MID),(u,87.18),(end,87.18),(end,MID))
        route(c,net,layer,1.6,(t,HEADER),(t,87.18))
        if t<u:route(c,net,layer,1.6,(t,87.18),(u,87.18))

def early(c):
    def add(*ps,layer='B'):
        route(c,'B_EARLY',layer,.5,*ps)
    add((6.9,17.78),(10.26,14.42),(14.65,14.42),(20.67-df,8.4+df),(29.21,8.4+df),(29.21,18.6+df),layer='F')
    add((29.21,18.6+df),(39.90,29.29+df),(39.90,66.0),(39.90,HEADER))
    add((39.90,66.0),(52.70,66.0),(132.40,66.0),(132.40,RIGHT))
    add((52.7,66.0),(52.7,HEADER))

def plates(c):
    def add(*ps,layer='In2'):
        route(c,'B_PRE',layer,.5,*ps)
    add((6.9,57.78),(11.29,57.78),(14.65,61.14),(23.25+dr,61.14),(29.21,55.18+dr),(29.21,44.98+dr),layer='F')
    add((29.21,44.98+dr),(41.99+dr,32.20),(84.145+df,32.20),(97.745,18.6+df),(97.745,8.4+df))
    add((29.21,55.18+dr),(29.21,62.93),(32.28,66.0),(32.28,HEADER))
    add((32.28,66.0),(60.32,66.0),(140.02,66.0),(140.02,RIGHT))
    xA,xB=A+3*PAIR+10.16,B
    mid=r((xA+xB)/2)
    add((60.32,66.0),(60.32,HEADER),(60.32,85.525),(mid,87.0),(mid,LADDER[0]))
    add((xA,LADDER[0]),(mid,LADDER[0]),(xB,LADDER[0]))
    for x in (xA,xB):add(*[(x,y) for y in LADDER])
    add((mid,87.0),(118.8,87.0),(122.22,90.42),(122.22,98.6),(125.0+dl,101.38+dl),(130.5,101.38+dl))

def screen(c):
    def add(*ps):
        route(c,'B_SCREEN','In1',.8,*ps)
    add((150.245,44.98+dr),(150.245,55.18+dr),(150.245,65.50))
    add((150.245,44.98+dr),(152.395-dr,47.13),(167.78,47.13))
    add((83.18,HEADER),(83.18,65.50),(118.2,65.50),(150.245,65.50),(162.88,65.50),(162.88,RIGHT))
    add((118.2,65.50),(118.2,HEADER),(118.2,83.70),(128.26+dl,LOW),(130.5,LOW))
    for net,layer,x,y,z in [('SCREEN_LIMITED','In4',75.56,110.58,155.26),('SCREEN_MON','In5',67.94,102.96,147.64)]:
        route(c,net,layer,.4,(x,HEADER),(x,65.5),(y,65.5),(z,65.5),(z,RIGHT))
        route(c,net,layer,.4,(y,65.5),(y,HEADER))

    add((167.78,47.13),(167.78,47.98),(169.5,49.7))
    route(c,"B_SCREEN","In5",.8,(167.78,47.13),(167.78,47.86),(168.17,48.25))

def raw_feed(c):
    route(c,"B_RECT","In5",2,(183,7.3),(179.4,10.9))
    route(c,"B_RECT","In5",.9,(179.4,10.9),(176.6,13.7),(176.6,16.65),(167.78,16.65))
    route(c,"B_RECT","In5",.9,(176.6,16.65),(176.6,34.2),(178.2,35.8))
    route(c,"B_RECT","In5",2,(178.2,35.8),(178.2,38.5),(179.3,39.6))
    def add(*ps):
        route(c,'B_RAW','In3',.9,*ps)
    add((90.8,HEADER),(90.8,66.0),(168.725,66.0),(171.375,68.65))
    add((171.375,71.25),(171.375,76.965+dj),(170.5,RIGHT))
    add((167.78,31.89),(168.27,31.4),(184.6,31.4))
    add((170.5,RIGHT),(170.66-dj,78),(200,78))
    add((170.5,RIGHT),(170.5,83.78),(163.13,91.15),(157.88,91.15),(157.88,100.5))

def ground(c):
    def add(*ps,layer='In6',w=.6):
        route(c,'GND',layer,w,*ps)
    add((225.98,100.50),(225.98,95.5),(225.98,91.15),(222.375,87.545),(222.375,84.5),layer='In1',w=.35)
    add((225.98,95.5),(229.75,95.5),layer='In1',w=.35)
    for x,y in [(81.71,8.4+df),(81.71,44.98+dr),(97.745,44.98+dr),(150.245,8.4+df)]:
        add((x,y),(x,y+10.2),w=1)
    add((81.71,18.6+df),(81.71,44.98+dr),(97.745,44.98+dr),w=1)
    add((97.745,44.98+dr),(110.245+dr,32.48),(136.365+df,32.48),(150.245,18.6+df),w=1)
    add((97.745,55.18+dr),(103.665-dr,61.10),(125.30,61.10),(128.20,64.0),(158.5,64.0),(161.4,61.10),(174.725,61.10),(177.875,64.25),w=.7)
    add((125.30,61.10),(125.30,86.35),(134.15,86.35),(134.65,86.85),(137.0,86.85),(142.75,92.6),(143.91+dl,LOW),(CT,LOW),w=.9)
    c.via("GND",142.75,92.6)
    add((142.75,92.6),(143.91+dl,LOW),(CT,LOW),w=.9,layer="In1")
    add((125.3,86.35),(124.70,86.95),(122.3,86.95),(1.32,86.95),(1.32,98.00),(5.12,101.80),(A,101.80),w=.4)
    add((122.3,86.95),(122.3,97.5),(118.0,101.8),(B+3*PAIR+10.16,101.80),w=.4)
    for x in (A,B+3*PAIR+10.16): add(*[(x,y) for y in LADDER])

def changes(raw):
    c=Copper(raw)
    n=contacts(raw)
    take(c,n)
    resistors(c,n)
    early(c)
    plates(c)
    screen(c)
    raw_feed(c)
    ground(c)
    return c

