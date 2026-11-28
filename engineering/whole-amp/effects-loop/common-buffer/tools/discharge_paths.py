"""CB-024. Limit cross-bank fault current and discharge the rectified audio between notes."""
from contextlib import contextmanager
from functools import partial
from itertools import product
from unittest.mock import patch
import json
import multiprocessing
import re
import sys

from burst_memory import burst
import fixed_gain as gain
import live_bias_short
from low_cap_charger import receiver
import qualify_dual_bridge
from sic_shunt import MODEL_SHA
from vendor_bridge import DIODE_SHA


@contextmanager
def paths(diode, bleed_k, step_skew, *args, terminal_pF=390, charger_pf=(10,10), **kw):
    original = gain._load

    def insert(deck):
        for suffix in ('','B20'):
            deck,n = re.subn(r'(?m)^(Rleak18'+suffix+r' \S+ \S+) 22meg$',r'\g<1> '+str(bleed_k)+'k',deck)
            assert n==1
        original(deck)

    if step_skew and not kw.get('skew_ns'):
        kw.update(late_channel='B',skew_ns=step_skew)
    with patch.object(gain,'_load',insert),receiver(diode,terminal_pF,charger_pf,*args,**kw):
        yield


def check(spec):
    sic,diode,kind,bleed,res,skew,args,*caps=spec
    cap = caps[0] if caps else 390
    ctx=partial(paths,diode,bleed,skew,terminal_pF=cap)
    if kind=='burst':
        a,d,b=args
        row=burst((sic,a,d,None,False,-10,1),partial(ctx,bias_a=b[0],bias_b=b[1],second_diode=(45,50,.8)),'plus18')
        row.update(bias_A_V=b[0],bias_B_V=b[1])
    else:
        fixture=live_bias_short if kind=='charged' else qualify_dual_bridge
        with patch.object(fixture,'dual_bridge',ctx):
            if kind=='charged':
                # One bulk arm and eight ceramic arms. Each ceramic resistor is 8 times the equivalent.
                row=fixture.case((sic,*args),storage_resistance=res)
            else:
                row=fixture.case((sic,*args))
        for key in ('Cjo_pF','transit_ns','ratio'):
            row.pop(key,None)
    return dict(row,fixture=kind,terminal_pF=cap,bleed_kohm=bleed,added_branch_ohm=res,command_skew_ns=skew)


def cases(sic,diode):
    for bleed in (330,680,1500):
        for b in ((2,2),(0,2)):
            yield sic,diode,'burst',bleed,0,0,(135,100,b)
        for v,h in product((.135,13.5,135),(False,True)):
            yield sic,diode,'audio',bleed,0,0,('tone',v,h,2,2,None,0,False)
    for res,k,ch,sign in product((.15,.47),(-.25,.25),'AB',(-1,1)):
        yield sic,diode,'charged',680,res,2,(ch,'quiet',sign,None,30,k,1)
    for ch,sign,phase in product('AB',(-1,1),(90,270)):
        yield sic,diode,'charged',680,.47,2,(ch,'playing',sign,phase,30,-.25,1)


if __name__=='__main__':
    with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=1) as pool:
        rows=pool.map(check,cases(*sys.argv[1:3]),chunksize=1)
    (gain.MODULE/'results/discharge-paths.json').write_text(json.dumps(dict(
        diode_sha256=DIODE_SHA,sic_sha256=MODEL_SHA,rows=rows),indent=1,default=float)+'\n')
