"""Represent one fitted 10 kΩ drop as four thermal bodies and two independent copper endpoints."""
from pathlib import Path
from unittest.mock import patch
from math import pi,isclose
import json
import numpy as np
from scipy import sparse
from board_paths import heat,stack,transfer,L,E,CURRENT_FRACTION,SERIES,OLD,EXTRA,read
R= L.parent/'revision-b'
SHEET=R/'early-discharge/compact-350.json'
BANK=('R17',*EXTRA)
PARTS=read(SHEET)
PRIOR=heat.Sources
axial=stack.axial
RATE=np.array([1-CURRENT_FRACTION]+[CURRENT_FRACTION/3]*3)
OHM=1.e4/RATE[0]
assert isclose(1/OHM+1/3.e6,1/1.e4,rel_tol=1.e-14)
assert PARTS['spec']['ohm']==1.e6 and PARTS['spec']['lead_mm']==[.50,.60]


def apportioned(case):
    row=case.lands['R17']
    q=case.cards['R17']
    assert q['nodes']==['b_pre','b_early'] and q['value']=='10k'
    amps=row['A']
    watts=row['W']
    assert all(isclose(i,j,rel_tol=5.e-7,abs_tol=1.e-12)for i,j in [(amps,q['rms_A']),(amps*1.e4,q['rms_V']),
        (watts,q['mean_W']),(watts,amps**2*1.e4)])
    main=amps*RATE[0]
    aux=amps*CURRENT_FRACTION
    assert abs(main+aux-amps)<1.e-12 and abs(main*OHM-aux*3.e6)<1.e-10
    assert max(abs(watts*RATE-[main*main*OHM,*([aux**2*1.e6]*3)]))<1.e-9
    return dict(current_A=amps,voltage_V=q['rms_V'],power_W=watts,primary_A=main,secondary_A=aux,
        primary_ohm=OHM,parallel_ohm=1.e4,branch_ohm=3.e6,power_by_part_W=dict(zip(BANK,(watts*RATE).tolist())))


class Bank(axial.Axial):
    def __init__(self,p,d):
        self.ref=list(BANK)
        self.settings=d
        self.units=[]
        self.g=[]
        contacts=[]
        self.land={}
        geo=read(E/'power-geometry.json')['parts']
        cells=p.m.net.boards['power']
        ctx=p.m.options
        slender=d.lead_diameter_factor<.99
        for ref in BANK:
            pads=sorted(geo[ref]['pads'])
            assert [a[0]for a in pads]==['1','2']
            self.land[ref]=cells.contacts(geo[ref])
            if ref=='R17':
                length,diameter,wire,part,rating,span=26.,7.5,(.77 if slender else .80),'PAC500001002FAC000',5.,40.
            else:
                length,diameter,wire,part,rating,span=6.3,2.4,(.50 if slender else .55),PARTS['grade'],.6,PARTS['lands'][ref]['pitch_mm']
            pitch,view=axial.middle(cells,*pads,length,diameter)
            assert abs(span-pitch)<1.e-5
            contacts.extend([axial.contacts(cells,pad)for pad in pads]+[view])
            route=(pitch-length+diameter)/2+d.lift_mm
            area=pi*diameter*(length+diameter/2)
            lead=d.lead_W_mK*pi*(wire/2)**2/route*.001
            board=area*1.e-6*ctx.exchange*(1-d.air_fraction)
            air=area*1.e-6*(ctx.convection+ctx.exchange*d.air_fraction)
            self.g.append([lead,lead,board,air])
            self.units.append(dict(tag='power',key=ref,part=part,L_mm=length,D_mm=diameter,wire_mm=wire,pitch_mm=pitch,
               rated_70_W=rating,body_mm2=area,effective_length_mm=route,lead_W_K=lead,under_W_K=board,ambient_W_K=air))
        self.g=np.array(self.g)
        self.total=self.g.sum(axis=1)
        self.share=self.g[:,:3]/self.total[:,None]
        self.ga=self.g[:,3]
        ix,w=zip(*contacts)
        self.map=sparse.csr_matrix((np.concatenate(w),np.concatenate(ix),np.r_[0,np.cumsum([len(v)for v in ix])]),
                  shape=(len(ix),p.n))
        assert np.max(abs(np.ravel(self.map.sum(axis=1))-1.))<1.e-12


class Source:
    def __init__(self,p,d,rows,spacing,form):
        self.prior=PRIOR(p,d,rows,spacing,form)
        self.base=self.prior.base
        self.bank=Bank(p,d)
        self.ref=[*self.prior.ref,'R17']
        self.index=np.r_[self.prior.index,p.ids.index('R17')]
        assert len(set(self.index))==len(set(self.ref))==73

    def source(self,watts):return self.prior.source(watts[:-1])+self.bank.source(watts[-1]*RATE)

    def coupling(self,t):return self.prior.coupling(t)+self.bank.coupling(t)

    def report(self,t,watts,air):
        a,x,c=self.prior.report(t,watts[:-1],air)
        b,y,d=self.bank.report(t,watts[-1]*RATE,air)
        assert set(a).isdisjoint(b)and abs(sum(v['power_W']for v in b.values())-watts[-1])<1.e-12
        return {**a,**b},x+y,c+d


def calculate(problem,rows,case,state):
    ledger=apportioned(case)
    observe={}
    previous=heat.coupled.solve
    def solve(p,s,d):
        result,t=previous(p,s,d)
        observe['paths']={k:result['paths']['power'][k]for k in (*OLD,*SERIES)}
        assert len(result['paths']['power'])==121
        measure=observe['source'].bank
        observe['lands']={k:dict(mean_C=float(weights@t[index]+p.air),peak_C=float(max(t[index])+p.air))
                          for k,(index,weights)in measure.land.items()}
        return result,t
    def assemble(*args):
        observe['source']=Source(*args)
        return observe['source']
    with patch.object(heat,'Sources',assemble),patch.object(heat.coupled,'solve',solve):
        result,fields=heat.calculate(problem,rows,case,state)
    for k in ('peak_C','mean_C'):
        assert abs(observe['lands']['R17'][k]-result['land_C']['R17'][k])<1.e-7
    result['land_C'].update(observe['lands'])
    result.update(bank=ledger,feed_paths=observe['paths'])
    all_refs=list(dict.fromkeys(result['board']['power']['hottest']+list(EXTRA)))
    result['board']['power']['hottest']=sorted(all_refs,key=lambda k:-result['land_C'][k]['peak_C'])[:6]
    verify(result)
    return result,fields


def verify(result):
    assert len(result['devices'])==14 and len(result['land_C'])==435
    paths=result['feed_paths']
    row=result['bank']
    amps=row['secondary_A']
    assert abs(paths['B_PRE']['path']['sinks_A']['R17.1']-row['primary_A'])<1.e-12
    assert paths['B_PRE']['path']['sinks_A']['R550.1']==amps
    assert paths['B_EARLY']['path']['sinks_A']['R552.2']==-amps
    for k in SERIES:assert paths[k]['A']==amps and paths[k]['local_W']>=0.
    for ref in BANK:
        b=result['devices'][ref]
        total=b['to_under_W']+sum(b['to_pad_W'])+b['to_air_W']
        assert abs(total-b['power_W'])<1.e-10 and abs(b['power_W']-row['power_by_part_W'][ref])<1.e-11
        assert result['land_C'][ref]['peak_C']<=result['board']['power']['peak_C']+1.e-6
