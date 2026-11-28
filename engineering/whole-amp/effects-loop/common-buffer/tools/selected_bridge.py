"""CB-027. Check the same trial network under audio, thermal, hold-up and short conditions."""
from contextlib import contextmanager
from functools import partial
from itertools import product
import json
import multiprocessing
import re
import sys
from unittest.mock import patch

import fixed_gain as gain
from bridge_reservoir import trial
from burst_memory import burst
from discharge_paths import paths
import live_bias_short
import qualify_dual_bridge
from sic_shunt import MODEL_SHA
from vendor_bridge import DIODE_SHA


@contextmanager
def circuit(diode,temp,limit,cap,bleed,*args,**kw):
    original=gain._load
    def insert(deck):
        deck,n=re.subn(r'(?m)^(Rlimit18(?:B20)? \S+ \S+) 2.2$',r'\g<1> '+str(limit),deck)
        assert n==2
        if temp is not None:
            assert not re.search(r'(?im)^\.temp ',deck)
            deck=deck.rsplit('\n.end',1)[0]+f'\n.temp {temp}\n.end'
        original(deck)
    with patch.object(gain,'_load',insert),paths(diode,bleed,0,*args,terminal_pF=cap,**kw):
        yield


def run(spec):
    sic,diode,kind,temp,limit,cap,bleed,args=spec
    ctx=partial(circuit,diode,temp,limit,cap,bleed)
    if kind=='finite':
        sign,phase=args
        pair=partial(ctx,bias_a=1.8,bias_b=0,second_diode=(45,50,.8))
        row=trial((sic,1,8,.25,sign,phase,1,2.),shunt_context=pair,storage_resistance=.15)
    elif kind=='burst':
        amp,quiet,a,b=args
        pair=partial(ctx,bias_a=a,bias_b=b,second_diode=(45,50,.8))
        row=burst((sic,amp,quiet,None,False,-10,1),pair,'plus18')
        row.update(bias_A_V=a,bias_B_V=b)
    else:
        module=live_bias_short if kind=='charged' else qualify_dual_bridge
        with patch.object(module,'dual_bridge',ctx):
            if kind=='charged':
                row=module.case((sic,*args),storage_resistance=.15)
            else:
                row=module.case((sic,*args))
        for key in ('Cjo_pF','transit_ns','ratio'):
            row.pop(key,None)
    return dict(row,fixture=kind,forced_temp_C=temp,limit_ohm=limit,terminal_pF=cap,bleed_kohm=bleed)


def cases(sic,diode):
    for cap,bleed,v,hot in product((554.4,565.6),(4653,4747),(.135,4.27,13.5,22,42.7,85,135),(False,True)):
        yield sic,diode,'audio',None,3.3,cap,bleed,('tone',v,hot,2,2,None,0,False)
    for q,bi in product((100,1000,10000),((2,2),(0,2),(2,0))):
        yield sic,diode,'burst',None,3.3,554.4,4747,(135,q,*bi)
    for temp,ch,sgn,k in product((-25,27,85),'AB',(-1,1),(-.25,.25)):
        yield sic,diode,'charged',temp,3.3,554.4,4747,(ch,'quiet',sgn,None,30,k,1)
    for temp,leg,sgn,p in product((-25,85),'AB',(-1,1),(0,90,180,270)):
        a,b=(0,1.8) if leg=='B' else (1.8,0)
        yield sic,diode,'playing',temp,3.3,565.6,4653,('playing',p,sgn,a,b,leg,20,False)
    for temp,sgn,p in product((-25,85),(-1,1),(90,270)):
        yield sic,diode,'finite',temp,3.3,560,4700,(sgn,p)


if __name__=='__main__':
    with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=1) as pool:
        rows=pool.map(run,cases(*sys.argv[1:3]),chunksize=1)
    (gain.MODULE/'results/selected-bridge.json').write_text(json.dumps(dict(
        diode_sha256=DIODE_SHA,sic_sha256=MODEL_SHA,capacitor_branch_damping_ohm=.15,rows=rows),
        indent=1,default=float)+'\n')
