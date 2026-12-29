"""Check the two clean blocking parts against the original faults and the prior common block."""
import json
from itertools import product
from hashlib import sha256
from pathlib import Path
import numpy as np
import panel as p
PICK='dual220'
OUT=p.REV/'evidence/panel.json'


def tests():
    results={}
    for name in p.CHOICES:
        cold=[]
        for f in (None,*p.faults(name)):
            cold.append(p.simulate(name,f))
            cold.append(p.simulate(name,f,corner=True,spread=1.05))
        hot=[p.simulate(name,f,False) for f in p.faults(name)]
        results[name]=dict(cold=cold,warm=hot,highest_cold_V=max(x['panel_max_V'] for x in cold),
                 highest_warm_V=max(x['panel_max_V'] for x in hot),peak_grid_A=max(x['grid']['peak_A'] for x in hot))
    exact=[p.simulate(pick,'C2',corner=corner,precise=True,blockscale=1.05 if corner and pick=='old' else 1.)
           for corner in (False,True) for pick in ('native','old')]
    for q in exact:
        old=p.COLD['selected_voltage_sensitivity' if q['corner'] else 'nominal'][int(q['variant']=='old')]
        assert abs(q['initial_or_final_dc_V']['top']-old['steady_V']['top'])<.0001
        if q['variant']=='old':
            assert abs(q['observed']['top']['peak_V']-old['panel_max_in_12s']['top']['V'])<.001,(q,old)
    return results,exact


def reserve(variant):
    cold=[]
    for fault,skew,trim,leak in product([None,*p.faults(variant)],(-.05,.05),((20.9e6,23.1e6),(23.1e6,20.9e6)),
                              ((1.e9,1.e11),(1.e11,1.e9))):
        cold.append(p.simulate(variant,fault,corner=True,trim=trim,skew=skew,leak=leak,bleed=10.5e6))
    for f in (None,'C2','C3','C4'):
        cold.append(p.simulate(variant,f,corner=True,spread=1.05,trim=(23.1e6,23.1e6),leak=(1.e11,1.e11)))
    hot=[]
    for f,skew,trim,us in product(('CblockA','CblockB'),(-.05,.05),((20.9e6,23.1e6),(23.1e6,20.9e6)),(.1,1.,10.)):
        q=p.simulate(variant,f,False,trim=trim,skew=skew,leak=(1e9,1e11),transition=us*1.e-6,precise=True)
        hot.append(q)
    for f in ('C2','C3','C4'):
        hot.append(p.simulate(variant,f,False,trim=(20.9e6,23.1e6),leak=(1.e11,1.e9),precise=True))
    # The midpoint network can fail as well. Change one secondary component at a time.
    others=[]
    for label,a,b,c in [('top open',1e12,22e6,1e7),('bottom open',22e6,1e12,1e7),
           ('top short',10.,22e6,1e7),('bottom short',22e6,10.,1e7),
           ('bleed open',22e6,22e6,1e12),('bleed short',22e6,22e6,10.)]:
        others.append(dict(label=label,result=p.simulate(variant,None,True,True,trim=(a,b),bleed=c)))
    print('adverse',len(cold),len(hot),len(others),flush=True)
    checks=[]
    for f in ('CblockA','CblockB'):
        for tag,n in [('upper',0),('lower',1)]:
            d=p.circuit(variant,f,False,False)
            # A shorted resistor above the midpoint directly parallels the first capacitor.
            # A shorted lower resistor instead discharges the midpoint to ground.
            old='Bfault '+('plate half' if f=='CblockA' else 'half feed')
            a,b=('plate','half') if n==0 else ('half','0')
            start=d.index(old+' ')
            stop=d.index('\n',start)
            d=d[:start]+f'Bfault {a} {b} I=V({a},{b})*(1.e-14+.1*V(ctrl))'+d[stop:]
            if f=='CblockB':continue
            nodes=p.PANELS+['k2','plate','half','feed']
            dc,t,v=p.src.solve(d,nodes,1.25e-7,.004)
            stats=p.harvest(v,t,.001)
            checks.append(dict(part=tag,hash=sha256(d.encode()).hexdigest(),initial_dc_V=dc,wave=stats,
                   min_grid_V=float(min(v['top']-v['k2'])),max_grid_V=float(max(v['top']-v['k2'])),
                   highest_panel_V=max(stats[k]['max_abs_V'] for k in p.PANELS)))
    return cold,hot,others,checks


def run():
    series,control=tests()
    print('first',[(n,round(s['highest_cold_V'],2),round(s['highest_warm_V'],2)) for n,s in series.items()],flush=True)
    cold,hot,opens,short=reserve(PICK)
    summary=dict(cold_V=max(q['panel_max_V'] for q in cold),warm_V=max(q['panel_max_V'] for q in hot),
            peak_grid_A=max(q['grid']['peak_A'] for q in hot),peak_grid_C=max(q['grid']['charge_C'] for q in hot),
            cold_after_V=max(q['panel_dc_V'] for q in cold if q['fault'] in ('C2','C3','C4')),
            divider_cold_V=max(q['result']['panel_max_V'] for q in opens),divider_warm_V=max(q['highest_panel_V'] for q in short))
    print(summary)
    result=dict(hardware_verified=False,source_sha256=sha256(p.src.RESULT.read_bytes()).hexdigest(),
        method='At full clean treble, bass and volume compare single faults. Use the earlier ideal cold source and the loaded warm rail. Use 10 Gohm per film for the first split case. Check 1 and 100 Gohm leakage asymmetry. The warm fault begins at 1 ms and reaches 10 ohms at the selected rise time. Observe for 3 ms after onset. No breakdown, contact arc, flashover, unpowered tube leakage or wiper motion is inferred.',
        guard_V=p.RAIL,warm_V=p.LIVE,controls=control,comparison=series,working=PICK,selected_cold=cold,
        selected_warm=hot,divider_cold=opens,divider_warm=short,summary=summary)
    OUT.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run()
