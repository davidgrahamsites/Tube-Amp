"""Resolve the midpoint-resistor failure. Keep both grading strings and test the limits of each pot."""
from pathlib import Path
import json
from hashlib import sha256
from itertools import product
import numpy as np
import panel as p
from panel_faults import PICK

NODES=['plate','half','feed','top','tw','bt','bb','grid','t_w1','t_w2']
FAULTS=dict(upper1=('plate','t_w1'),upper2=('t_w1','half'),bottom1=('half','t_w2'),bottom2=('t_w2','0'),
            bleed=('feed','0'))


def split(d):
    d=d.replace('Rtop plate half 22000000','Rtopa plate t_w1 11meg\nRtopb t_w1 half 11meg')
    d=d.replace('Rbot half 0 22000000','Rbota half t_w2 11meg\nRbotb t_w2 0 11meg')
    assert d.count('t_w1')==2 and d.count('t_w2')==2
    return d


def motion(parts,treble,bass,volume):
    p=parts
    return f"""Rva top tw {max(1,(1.-treble)*p.RV1)}
Rvb tw bt {max(1,treble*p.RV1)}
Rba bt bb {max(1,bass*p.RV2)}
Rfoot bb 0 {p.R6}
Rga tw grid {max(1,(1.-volume)*p.RV3)}
Rgb grid 0 {max(1,volume*p.RV3)}
"""


def sampled(cold,pair,fault=None,failure=None,sign=1,active=True,step=None,*,finish=None,extension=None):
    corner=cold
    parts=p.src.Parts(**p.COLD['selected_voltage_sensitivity' if corner else 'nominal'][0]['parts_ohm_F'])
    cap=1.05 if cold else 1.
    d=split(p.circuit(PICK,fault,cold,corner,spread=cap,leak=(1.e10,1.e10)))
    a=d.index('Rtreble top')
    b=d.index('\n',d.index('Rvolume top'))
    extra=motion(parts,*pair)
    if not active:extra+='Rchannel grid 0 .05\n'
    d=d[:a]+extra+d[b:]
    if not cold:d=d.replace('XV1B p2 top k2','XV1B p2 grid k2')
    if failure is not None:
        d=d.rstrip()+'\n'
        assert fault is None and d.endswith('.end\n')
        lhs,rhs=FAULTS[failure]
        if cold:
            d=d.replace('.end\n',f'Rbad {lhs} {rhs} 10\n.end\n')
        else:
            if sign>0:
                trial=f'Vattack fire 0 PWL(0 0 .001 0 .001001 1)\nBbad {lhs} {rhs} I=v({lhs},{rhs})*(1e-14+.1*v(fire))'
            else:
                rname={'upper1':'Rtopa','upper2':'Rtopb','bottom1':'Rbota','bottom2':'Rbotb','bleed':'Rbleed'}[failure]
                existing,=[x for x in d.splitlines() if x.startswith(rname+' ')]
                ohms=10e6 if failure=='bleed' else 11e6
                d=d.replace(existing+'\n','')
                trial=f'Vattack fire 0 PWL(0 1 .001 1 .001001 0)\nBbad {lhs} {rhs} I=v({lhs},{rhs})*(1e-14+v(fire)/{ohms})'
            d=d.replace('.end\n',trial+'\n.end\n')
        assert d.count('Rbad ' if cold else 'Bbad ')==1
    if cold:step,end=(step or .002),5.
    elif failure:step,end=(step or .002),8.
    else:step,end=(step or .5e-6),.004
    if finish is not None:end=finish
    dc,t,v=p.src.solve(d,NODES+([] if cold else ['k2']),step,end,cold=cold)
    on=t>=(0 if cold else .001)
    traces={'treble':v['top']-v['bt'],'bass':v['bt']-v['bb'],'volume':v['tw']}
    panel=['top','tw','bt','bb','grid']
    def magnitude(w):
        return float(max(abs(w[on])))
    mean_watts=dict()
    for name,lhs,rhs in [('Rva','top','tw'),('Rvb','tw','bt'),('Rba','bt','bb'),('Rga','tw','grid'),('Rgb','grid',None)]:
        r=float(next(x.split()[-1] for x in d.splitlines() if x.startswith(name+' ')))
        dv=v[lhs]-(0. if rhs is None else v[rhs])
        power=dv[on]**2/r
        mean_watts[name]=dict(peak_W=float(max(power)),J=float(np.trapezoid(power,t[on])))
    return dict(**(extension(t,v,on,mean_watts,d) if extension else {}),deck=sha256(d.encode()).hexdigest(),step_s=step,cold=cold,controls=pair,channel=active,capacitor=fault,
         resistor=failure,open=sign<0,max_abs_V=max(magnitude(v[n]) for n in panel),max_feed_V=magnitude(v['feed']),
         final_abs_V=max(abs(float(v[n][-1])) for n in panel),pot_V={k:magnitude(z) for k,z in traces.items()},
         track=mean_watts,grid_V=None if cold else [float(min((v['grid']-v['k2'])[on])),float(max((v['grid']-v['k2'])[on]))])


def run():
    extreme=list(product((0.,1.),repeat=3))+[(.5,.5,.25),(.5,.5,1.)]
    r=[]
    for part in FAULTS:
        for pair in ((1.,1.,1.),(.5,.5,.25)):
            r.append(sampled(True,pair,failure=part))
            for sign in (1,-1):r.append(sampled(False,pair,failure=part,sign=sign))
    assert min(z['max_abs_V'] for z in r if not z['cold'] and z['resistor'] in ('bottom1','bottom2'))>.01
    assert len({z['deck'] for z in r})==len(r)
    print('divider',max(z['max_abs_V'] for z in r if not z['cold']),flush=True)
    c=[]
    for pair in extreme:
        for active in (False,True):
            for fault in (None,*p.faults(PICK)):
                c.append(sampled(True,pair,fault,active=active))
                if fault in ('CblockA','CblockB'):c.append(sampled(False,pair,fault,active=active))
        print('pair',pair,flush=True)
    refine=[]
    for seq in ([x for x in c if not x['cold']],[x for x in c if x['cold']],[x for x in r if not x['cold']]):
        q=max(seq,key=lambda z:z['max_abs_V'])
        m=sampled(q['cold'],q['controls'],q['capacitor'],q['resistor'],-1 if q['open'] else 1,q['channel'],q['step_s']/4)
        refine.append(dict(initial=q,refined=m,delta=abs(q['max_abs_V']-m['max_abs_V'])))
    summary={name:max((q['max_abs_V'] for q in runs),default=0) for name,runs in
       [('divider_cold',[x for x in r if x['cold']]),('divider_warm',[x for x in r if not x['cold']]),
       ('caps_cold',[x for x in c if x['cold']]),('caps_warm',[x for x in c if not x['cold']])]}
    print(summary,[d['delta'] for d in refine])
    (p.REV/'evidence/graded-panel.json').write_text(json.dumps(dict(hardware_verified=False,choice=PICK,
        method='Represent both 22 megohm legs as two 11 megohm parts each. Check a single open or short after warmup. Use the earlier high cold panel tolerances. Load the volume wiper with V1B during warm faults and optionally K1 in the inactive position. The one-ohm end stops represent limits. The reported energies integrate the simulated intervals only.',
        divider=r,capacitors=c,refinement=refine,summary=summary),indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run()
