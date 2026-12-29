"""Rigid trial relative to the existing baffle. No chassis or wiring updates."""
from pathlib import Path
from itertools import product,combinations
from math import hypot,sqrt
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from trial import HOT,joined,expand,boxes,speaker_gap,swept,block,offset,CAB,REV
W=REV.parent
L=W/'revision-b-layout'
def read(p):return json.loads(p.read_bytes())
ORIGINAL=read(D.parent/'evidence/check.json')['parts']
PROFILE=read(L/'build-review/evidence/profiles.json')
REG=read(W/'mechanical/fit-register.json')
FRAME=read(W/'three-board-layout/chassis.json')
CONF=read(L/'fit/trial.json')
SUPPORT=160
def rearrange(h=117,lid=380):
    Y=9
    p=dict(ORIGINAL)
    p.update(T1=offset(p['T1'],(-2,1,0)),tray=block((14,Y,lid-h),(440,130,h)),
             Mable=block((114,10,7),(63,80,68)),OT=offset(p['OT'],(0,1,-45)),
             AUX=block((122,95,128),(88,54,88)),
             branch=block((6,114,192),(86,35,50)),tap=offset(p['tap'],(0,0,-20)),
             tank=block((200,10,1),(149.5,60,36.5)),RCA=block((200,70,1),(149.5,40,36.5)),
             canLow=offset(p['canLow'],(0,1,-3)),canHigh=offset(p['canHigh'],(0,1,-7)))
    for k in ['feed','dc']:
        p[k]=list(p[k]);p[k][5]=lid-h-8
    return p
def envelope(a,allow):
    b=list(expand(a,allow))
    for i in [0,2]:
        b[i]-=3*allow
        b[i+3]+=3*allow
    return b
def assess(p,driver,allow=1,adapter=3,depth=155):
    obs={k:expand(v,allow)for k,v in p.items()}
    gaps={a+'/'+b:boxes(obs[a],obs[b]) for a,b in combinations(obs,2)if frozenset((a,b)) not in joined}
    # The lid and tank mounts touch the top and base by design.
    for k,v in obs.items():
        gaps[k+'/wall']=min(v[0],v[1],467-v[3],depth-v[4],p['tray'][5]-v[5]if k!='tray'else 99,v[2]if not(p['tank'][2]==1 and k in ('tank','RCA'))else 99)
        a=envelope(p[k],allow)
        gaps[k+'/driver']=speaker_gap(a,driver)
        gaps[k+'/ring']=speaker_gap(a,(264,190,SUPPORT,0,adapter))
    return dict(checks=len(gaps),min=min(gaps.values()),hits={k:round(v,6)for k,v in gaps.items()if v<5-1e-7},
      close=sorted(gaps.items(),key=lambda t:t[1])[:20])


def primary(H=445,depth=158):
    p=dict(ORIGINAL)
    p['tray']=block((14,12,H-117),(440,130,117))
    for k in ('T1','OT'):
        p[k]=offset(p[k],(0,1,0))
    p['OT']=offset(p['OT'],(0,0,3))
    p['T1']=offset(p['T1'],(-3,0,0))
    p['branch']=block((6,114,212),(86,35,50))
    for k in ('tank','RCA'):
        p[k]=offset(p[k],(0,6,0))
    for k in ('canLow','canHigh'):
        p[k]=offset(p[k],(0,4,0))
    p['Mable']=block((114,12,7),(63,80,68))
    p['control']=offset(p['control'],(0,5,0))
    p['AUX']=offset(p['AUX'],(-4,1,2))
    for k in ['feed','dc']:
        p[k]=list(p[k]);p[k][5]=H-117-8
    return p

def option(H=436,depth=158):
    p=primary(H,depth)
    for k,x,z in [('Mable',-3,-1),('ac',-5,0),('fuse',.8,-3),('feed',-5,0),('entry',-5,0),('left',-5,0)]:
        p[k]=offset(p[k],(x,0,z))
    p['bridge']=block((152,126,96),(217,12,12))
    p['tap']=offset(p['tap'],(-5,0,0))
    p['branch']=block((6,114,212),(81,35,50))
    return p

def stepped(h=437):
    p=option(h)
    p['tray']=offset(p['tray'],(0,-3,0))
    for k in ('canLow','canHigh'):p[k]=offset(p[k],(0,-3,0))
    return p

def step_review(p,s):
    d=assess(p,s,1,3,155)
    core=[*s[:2],129.5,0,6]
    d['core']={k:speaker_gap(envelope(b,1),core)for k,b in p.items()}
    d['hits'].update({k+'/boss':v for k,v in d['core'].items()if v<5-1e-8})
    d['min']=min(d['min'],min(d['core'].values()))
    d['checks']+=len(d['core'])
    return d

