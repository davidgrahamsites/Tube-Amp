"""Calibrate the one-stage return with the recovered diode file and the held mixer load."""
from itertools import product
import json
from math import sqrt, log10
from pathlib import Path
from types import SimpleNamespace
import sys
import numpy as np

REV=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(REV/'power'),str(REV.parent/'design-review'/'tools')]
from warm_net import m, vendor_models
from return_transients import trial, BASIS, NOM, LIMITS, fixture_hash, harmonic_metrics
from return_review import RF, NOMINAL, NAMES

VALUES=(*NOMINAL,1.5e-6)
PARTS=('Rtop','Rbottom','Rlp1','Rlp2','Ccouple','Clpfb','Clpg','Reqchip','Ceqchip')
LEG=4990+NOM['trimmer_ohm']
TARGET=BASIS['low_level_target_Vrms']
TEMP=60
MAX_TOL=.001+TEMP*25e-6
C_TOL=.01+TEMP*30e-6
FIXED=5760


def original(folder):
    sic,diode,_,_,tlv=vendor_models(folder)
    models=SimpleNamespace(sic=sic,diode=diode,model=tlv)
    base=trial.trial_decks(models,BASIS['winding'])['one_stage']
    expected=fixture_hash(trial.set_gain(base,LEG,20))
    assert NOM['deck_sha256']==expected, (expected,NOM['deck_sha256'])
    # Remove the historic, disconnected PA340 branch. Keep the port load.
    pair=base[base.index('Roldstub '):base.index('RBLEED port')]
    for ref in ['VREC','RBIAS7','* Previous PA feedthrough lifted']:
        lines=[x for x in base.splitlines() if x.startswith(ref)]
        assert len(lines)==1
        base=base.replace(lines[0]+'\n','')
    base=base.replace(pair,'')
    base=m.replace_card(base,'R616','R616 OUT_BUF OUT_AC 560.0')
    base=m.replace_card(base,'R609')
    assert 'RWB wetw 0 100000' in base and 'RWT wettop wetw 1' in base
    assert 'XPOWER ' not in base
    return base


def replace(d,ref,x):
    card,=[s for s in d.splitlines() if s.startswith(ref+' ')]
    return trial.change(d,card,card.rsplit(' ',1)[0]+f' {x:.14g}')


def make(original,parts=VALUES,db=20,variant=None):
    d=original
    for name,x in zip(PARTS,parts,strict=True):
        d=replace(d,name,x)
    if variant:
        for key, value in variant.items():
            d=replace(d,key,value)
    leg=LEG
    for i in range(5):
        net=trial.set_gain(d,leg,db)
        vrms=trial.low_level_gain(net)*.1/sqrt(2)
        if abs(vrms-TARGET)<.00005:
            return net,leg,vrms
        leg=RF/((1+RF/leg)*TARGET/vrms-1)
    raise ValueError(('Trim failed',vrms,leg))


def proxy(hz,values):
    rt,rb,r1,r2,ci,cf,cg,rl,co=values
    s=2j*np.pi*hz
    z=rt+1/(s*ci)
    a=1+s*cg*(r1+r2)+s*s*r1*r2*cg*cf
    b=s*cg*(1+s*r2*cf)
    return abs(rl/(rl+1/(s*co))/(a*(1+z/rb)+z*b))


def extremes(c=C_TOL,stray=3,nominal=VALUES):
    # Initial film C ±5% plus 2% stress allowance. C0G actual C and board capacitance vary independently.
    tol=[MAX_TOL]*4+[.07,c,c,.2,.07]
    ordered=list(product((-1,1),repeat=len(tol)+2))
    table=[]
    for key in ordered:
        v=[n*(1+t*k) for n,t,k in zip(nominal,tol,key)]
        for i in (0,1):
            if key[-2+i]>0:
                v[5+i]+=stray*1e-12
        scale=proxy(1000,v)/proxy(1000,VALUES)
        table.append((v,scale))
    ranges={}
    for hz in (20,1000,20000):
        ratios=[(proxy(hz,v)/proxy(hz,VALUES)/(1. if hz==1000 else k),i,v) for i,(v,k) in enumerate(table)]
        ranges[hz]=[dict(ratio=r,ordinal=i,parts=v) for r,i,v in (min(ratios),max(ratios))]
    return dict(count=len(table),names=PARTS,limits=tol,added_shunt_pF=stray,bounds=ranges)


def travel(leg,ext,extra=0):
    g0=1+RF/leg
    reserves=[]
    for fixed in (4990,5490,5620,5760,5900):
        ends=[]
        for sign,row,db in zip((-1,1),ext['bounds'][1000],(19.,21.)):
            correction=10**((db-20.)/20)*row['ratio']*(1+extra*sign)
            end=fixed*(1-MAX_TOL*sign)+(110.6 if sign<0 else 5000*(1-.106)-110.6)
            required=RF*(1+sign*MAX_TOL)/(g0/correction-1)
            margin=(end-required)*sign
            ratio=g0/(1+RF*(1+sign*MAX_TOL)/end)/correction
            ends.append(dict(dB=db,scale=correction,guaranteed_end_ohm=end,required_ohm=required,
                             travel_left_ohm=margin,extra_change_pct=100*(ratio-1)))
        reserves.append(dict(fixed=fixed,nominal_trimmer_ohm=leg-fixed,ends=ends,
                             smallest_reserve_ohm=min(row['travel_left_ohm'] for row in ends)))
    return reserves


if __name__=='__main__':
    d=original(Path(sys.argv[1]))
    deck,leg,y=make(d)
    print('control',NOM['deck_sha256'],'modified',fixture_hash(deck),leg,y,flush=True)
    band=extremes()
    print('band',[[p['ratio'] for p in pair] for pair in band['bounds'].values()])
    print('travel',[(r['fixed'],round(r['smallest_reserve_ohm'],2)) for r in travel(leg,band)])
    print('travel plus 5%',[(r['fixed'],round(r['smallest_reserve_ohm'],2)) for r in travel(leg,band,.05)])
    (Path(sys.argv[1])/'rvbase.cir').write_text(deck)
