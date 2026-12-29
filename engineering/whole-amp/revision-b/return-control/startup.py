"""Weak-source LDO startup sensitivity. No regulator model or timing guarantee."""
from itertools import product
from math import log
from power import controls


def trial(vp,r,cin,cout,load,fraction):
    # Upper trial time if the regulator can keep this fraction of the headroom current.
    # The floor grants no input from the supply until 4.8 V is reached.
    initial=cin*r*log(vp/(vp-4.8))
    avail=(vp-4.8)/r
    excess=avail*fraction-load
    return dict(VP_V=vp,feed_ohm=r,Cin_uF=cin*1e6,Cout_uF=cout*1e6,
        load_mA=load*1e3,fraction=fraction,available_mA=avail*1e3,
        alone_ms=initial*1e3,net_mA=excess*1e3,
        startup_ms=(initial+cout*3.4/excess)*1e3 if excess>0 else None)

def study():
    i=sum(controls().values())
    rows=[trial(v,r,c,d,i,f)for v,r,c,d,f in product((13.1,14.25,15.75),(5049,5151),
        (.6e-6,1.2e-6),(20e-6,37.656e-6),(.5,.6,.75,1.))]
    vmin=(13.1-4.8)/5151
    return dict(rows=rows,count=len(rows),unresolved=sum(r['startup_ms'] is None for r in rows),
        needed_fraction=i/vmin,fastest_possible_ms=20e-6*3.12/(15.75/5049)*1e3,
        full_transfer_ms=max(r['startup_ms']for r in rows if r['fraction']==1.),
        fraction_60_ms=max(r['startup_ms']for r in rows if r['fraction']==.6),
        fail_10k=13.1-i*10100,
        short_5k1_peak_mA=15.75/5049*1e3,shunt_divider_mA=3.4/131670*1e3,
        open_shunt_V=15.75*131670/(131670+12000))
