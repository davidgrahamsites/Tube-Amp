"""Bind thermal inputs to numbered B1 positions. Reject a missing or repeated assignment."""
from dataclasses import dataclass
from functools import lru_cache
import csv
import math
import re
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'capture'))
from paths import R,W,E,read,dump,sha,pcb,NAMES


@lru_cache(maxsize=None)
def doc(name):return read(R/'evidence'/(name+'.json'))


@lru_cache(maxsize=None)
def geometry(tag):
    g=read(E/(tag+'-geometry.json'))
    assert g['pcb_hash']==sha(pcb(tag))
    return g['parts']


@lru_cache(maxsize=1)
def positions():
    rows={}
    with (E/'b1-positions.csv').open(encoding='utf-8-sig') as file:
        for v in csv.DictReader(file):
            t,k=v['board'],v['ref']
            assert k in geometry(t)
            full=t+'/'+k
            assert full not in rows
            rows[full]=dict(board=t,ref=k,value=v['value'],mpn=v['mpn'],kind=v['kind'],
                            circuit=geometry(t)[k]['sheet'].strip())
    assert len(rows)==444
    return rows


def ohm(label):
    w=label.split()[0]
    m=re.fullmatch(r'([0-9.]+)([kM]?)',w)
    if not m:raise ValueError(label)
    return float(m[1])*{'M':1.e6,'k':1.e3,'':1}[m[2]]


@dataclass
class Ledger:
    row:dict
    index:int
    bridge:dict
    heavy:bool
    cap_R:float=.5
    jack_R:float=.01

    def __post_init__(self):
        self.lands={}
        self.wave=self.row['windows'][-1]
        self.cards=self.wave['cards']
        self.parts={v['ref']:v for v in positions().values() if v['kind']!='mount'}
        assert len(self.parts)==430 and self.parts['NT630']['kind']=='net tie'
        self.aux=doc('aux-limits')['rows'][self.index]
        self.drive=doc('aux-currents')['rows'][self.index]
        self.supply=doc('jack-budget')['rows'][self.index]
        assert self.aux['digest']==self.bridge['model_hash']==self.drive['digest']==self.supply['digest']
        assert self.row['line_V']==self.supply['line_V']==self.aux['line_V']
        assert self.heavy==(self.aux['mode']=='expansion_stress')
        self.controller={}
        self.off={}

    def put(self,k,power,method,basis,amps=None,**inputs):
        assert k in self.parts and k not in self.lands,(k,self.lands.get(k))
        assert method in ('wave','equivalent','supply','bias','trial','open','inactive','copper')
        assert (power is None)==(method in ('open','copper'))
        assert amps is None or (amps>=0 and math.isfinite(amps))
        assert power is None or power>=0 and math.isfinite(power),(k,power)
        self.lands[k]=dict(W=power,type=method,note=basis,A=amps,inputs=inputs)

    def r(self,k):return ohm(self.parts[k]['value'])

    def amp(self,k,i,note,mode='trial',r=None):
        r=self.r(k) if r is None else r
        self.put(k,r*i**2,mode,note,abs(i),ohm=r)

    def volts(self,k,v,note,mode='trial',r=None):
        r=self.r(k)if r is None else r
        self.amp(k,v/r,note,mode,r)

    def source(self,k,device=None,style='wave',note=''):
        card=device or k
        v=self.cards[card]
        x=v['mean_W']
        assert x>=-1.e-6,(k,x)
        assert card[0] in 'DR'
        if card[0]=='R' and style=='wave':
            # A topology change must be named before a reference can inherit a deck result.
            assert math.isclose(v['rms_V'],self.r(k)*v['rms_A'],rel_tol=5.e-6,abs_tol=1.e-9),(k,card,v)
        self.put(k,max(x,0.),style,note or 'Warm circuit. Mean terminal power.',v['rms_A'],
                 card=card,rms_V=v['rms_V'],value=v['value'])

    def contact(self,k,i,note,n=1):
        self.put(k,n*self.jack_R*i*i,'trial',note,i,contacts=n,ohm_each=self.jack_R)

    def external(self,key,watts,method,note,**inputs):
        assert key not in self.off
        assert watts is None or math.isfinite(watts) and watts>=0,(key,watts)
        self.off[key]=dict(W=watts,type=method,note=note,inputs=inputs)

    def finished(self):
        for ref in self.parts:
            if ref in self.lands:continue
            if ref.startswith('J'):
                self.put(ref,None,'open','Contact resistance and current sharing need the harness.')
            elif ref.startswith('C'):
                self.put(ref,None,'open','Bypass loss needs ripple, leakage and impedance at operating temperature.')
            else:
                raise ValueError('Unassigned part '+ref)
        assert set(self.parts)==set(self.lands)
        return self.lands
