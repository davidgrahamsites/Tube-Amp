"""Translate the electrical review into pairwise CAD constraints."""
import csv
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'capture'))
from paths import R,E,read
sys.path.append(str(R/'rules'))
from spacing import pair,LEVELS

LEDGER=R/'evidence/conductor-ledger.csv'
# Panel wipers now travel to the physical pot harness.
ADDED={'main':{'CL_TREBLE_W':'process','DR_TREBLE_W':'process'},'power':{},'reverb':{}}
# Keep physical leads and metal out of elevated voltage paths.
AIR={k:v[2] for k,v in LEVELS.items()}
FACE={k:v[3] for k,v in LEVELS.items()}
FACE['milling']=AIR['milling']=1.


def entry(tag):
    info=read(R/'evidence/insulation.json')['boards'][tag]['named']
    tracks={q['net']:q for q in csv.DictReader(LEDGER.open()) if q['drawing']==tag}
    nets={net for r in read(E/(tag+'-source.json'))['positions'].values() for net in r['pins'].values() if net}
    assert not nets-set(tracks)-set(ADDED[tag]),nets-set(tracks)-set(ADDED[tag])
    plan={}
    for net in sorted(nets):
        row=tracks.get(net,{})
        key=row['level'] if row else ADDED[tag][net]
        old=info.get(net,{})
        assert AIR[key]>=float(old.get('old_air_mm') or 0)
        assert FACE[key]>=float(old.get('old_surface_mm') or 0)
        floor=max(float(row.get('drawing_floor_mm',.3)),float(old.get('inherited_width_mm',.3)))
        plan[net]=dict(level=key,air=AIR[key],face=FACE[key],floor=floor,path=row.get('duty','pot'))
    return plan


def distance(a,b):
    if 'milling' in (a,b):return 1.
    return pair(a,b)['surface_mm']


def gap(a,b):
    if 'milling' in (a,b):return 1.
    return pair(a,b)['air_mm']
