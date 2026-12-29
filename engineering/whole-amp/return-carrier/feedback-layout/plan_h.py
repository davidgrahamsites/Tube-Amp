"""Define the held U1B trial as an explicit change to the sealed G board."""
from pathlib import Path
from hashlib import sha256
from types import SimpleNamespace
from math import hypot
from copy import deepcopy
import json,sys

HERE=Path(__file__).resolve().parent
G=HERE.parent/'revision-g'
OVERLAY=HERE.parent/'feedback-trial'
E=HERE/'evidence'
SOURCE=G/'evidence'
NAME='T05_Return'
PAGE='01_filter.kicad_sch'
PCB=NAME+'.kicad_pcb'
SCH=NAME+'.kicad_sch'
PRO=NAME+'.kicad_pro'
TAG='T05-H'
BLOCK=dict(hold=True,release=False,operation_authorized=False,order=False,hardware_verified=False)
RES='Resistor_SMD:R_0603_1608Metric'
CAP='Capacitor_SMD:C_0603_1608Metric'
POSITIONS={'R219':[40.72,31,-90],'R220':[35.9,30.40,180,'B'],'C148':[34.30,32.625,180,'B']}
NETWORK={'R219':['499','EQMID','FB'],'R220':['499','FB','COMP'],'C148':['2.2n','COMP','GND']}
VIA=['FB',36.725,31.635,.6,.3]
sys.path.insert(0,str(G))
from board_model_g import pads,box


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def save(path,data,check=False):
    s=json.dumps(data,sort_keys=True,ensure_ascii=False,indent=1,allow_nan=False)+'\n'
    if check:assert path.read_text()==s,path
    else:path.write_text(s)


def source():
    seal=read(SOURCE/'seal.json')
    assert seal['revision']=='T05-G' and seal['hold'] and not seal['release']
    assert len(seal['files'])==30
    for name,code in seal['files'].items():assert sha(G/'board'/name)==code
    for name,code in seal['evidence'].items():assert sha(SOURCE/name)==code
    return seal


def packages():
    entries={}
    for ref in POSITIONS:
        is_r=ref[0]=='R'
        page,mpn,code=('921770','RT0603BRD07499RL','C861432') if is_r else ('34318','CL10C222JB8NNNC','C33353')
        record=read(E/(page+'.json'))
        row=record['record']
        assert (row['productModel'],row['productCode'],row['encapsulationModel'])==(mpn,code,'0603')
        assert record['page']==f'https://item.szlcsc.com/{page}.html'
        assert record['total']==sum(int(record[k]or 0)for k in ['Guangdong','Jiangsu'])>=20
        value,p,q=NETWORK[ref]
        entries[ref]=dict(value=value,device='Device:'+ref[0],footprint=RES if is_r else CAP,
            fields={'Trial part':mpn,'China code':code,'Source ref':ref,
                'Carrier note':'U1B feedback trial. Confirm fitted performance.'},
            pins={'1':p,'2':q},pad_only=False,datasheet='')
    return entries


def identity():
    rows=read(SOURCE/'identity.json')['components']
    assert len(rows)==288 and not set(rows)&set(NETWORK)
    assert rows['U1']['pins']['6']==rows['U1']['pins']['7']=='EQMID'
    rows['U1']['pins']['6']='FB'
    rows.update(packages())
    return dict(**BLOCK,revision=TAG,components=rows)


def shapes(folder):
    lib=read(SOURCE/'fit.json')['library'].copy()
    addon=read(folder/'additions.json')
    assert addon[RES]==lib[RES]
    if CAP in lib:assert addon[CAP]==lib[CAP]
    lib.update(addon)
    rows=identity()['components']
    return SimpleNamespace(shapes={ref:lib[row['footprint']]for ref,row in rows.items()},rows=rows)


def routes():
    old=read(SOURCE/'fine.json')
    pos=deepcopy(old['positions'])
    pos.update(POSITIONS)
    assert pos['U1']==[36,31,0]
    assert ['GND',33.525,34.27,.6,.3]in old['vias']
    # Remove the follower link and the old output feed from pin 6 to the first long leg.
    cut=[r for r in old['tracks']if r[0]=='EQMID'][:4]
    assert cut==[['EQMID',0,.26,a,b]for a,b in zip(
        [[38.475,30.365],[38.475,31.635],[36.68,31.635],[36.49,31.825]],
        [[38.475,31.635],[36.68,31.635],[36.49,31.825],[36.49,38.82]])]
    add=[]
    def chain(net,z,w,*nodes):
        for u,v in zip(nodes,nodes[1:]):
            a,b=round(abs(u[0]-v[0]),5),round(abs(u[1]-v[1]),5)
            assert a+b>0 and (a==0 or b==0 or a==b)
            add.append([net,z,w,list(u),list(v)])
    # Start the original load at pin 7. Bypass the new via under the IC.
    chain('EQMID',0,.26,(38.475,30.365),(36.72,30.365),(35.915,31.17),
        (35.915,32.5),(36.49,33.075),(36.49,38.82))
    chain('EQMID',0,.25,(38.475,30.365),(40.13,30.365),(40.32,30.175),(40.72,30.175))
    chain('FB',0,.25,(36.725,31.635),(38.475,31.635),(40.13,31.635),(40.32,31.825),(40.72,31.825))
    chain('FB',7,.25,(36.725,31.635),(36.725,30.4))
    chain('COMP',7,.25,(35.075,30.4),(35.075,32.625))
    chain('GND',7,.30,(33.525,32.625),(33.525,34.27))
    tracks=[r for r in old['tracks']if r not in cut]+add
    assert len(tracks)==1857-4+len(add)
    return dict(positions=pos,tracks=tracks,vias=old['vias']+[VIA],removed=cut,added=add)


def placement(folder,design):
    layout=shapes(folder)
    ref=design['positions']
    result={}
    for r,q in POSITIONS.items():
        x,y,u,v=box(q,layout.shapes[r])
        gaps=[]
        for other,p in ref.items():
            if other==r:continue
            if p[3:]!=q[3:]and not any(z[6]for z in layout.shapes[other]['pads']):continue
            a,b,c,d=box(p,layout.shapes[other])
            assert x>=c or u<=a or y>=d or v<=b,(r,other)
            gaps.append((hypot(max(0,x-c,a-u),max(0,y-d,b-v)),other))
        best,neighbor=min(gaps)
        result[r]=dict(area=[x,y,u,v],closest_courtyard_mm=round(best,5),nearest=neighbor,
            pads=list(pads(q,layout.shapes[r])))
    return result
