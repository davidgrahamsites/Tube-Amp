"""Screen a second doubler diode against the warm source limits.

Keep the original STPS10L60D generator untouched. Adjust only its diode
equation and off-current source for the STPST10H100SF. Input to both:
ST DS13612 Tables 3 and 5 for the PSMC device. Cold offsets are sensitivity cases.
"""
from hashlib import sha256
from itertools import product
from unittest.mock import patch
import json
import sys
from pathlib import Path
import heater_feed as h


PARAMS={'cold':(.690,.800,26e-6),'25C':(.590,.700,26e-6),'125C':(.520,.620,.0135)}
BASE=h.add_heater_feed


def substitute(temp):
    vf5,vf10,leak=PARAMS[temp]
    def replace(*args,**kw):
        kw['fast_rectifier']=(vf5,vf10)
        kw['leakage_A']=h.CAPS[47000][1]+leak
        return BASE(*args,**kw)
    return replace


def case(i,j,ac,dc,scale,step=20e-6):
    with patch.object(h,'add_heater_feed',substitute(h.PROFILES[j][-1])):
        row=h.simulate(i,j,47000,(ac,dc),scale,dt=step)
    row['part']='STPST10H100SF'
    return row


def initial():
    rows=[]
    for ac in (5,10,15,20,25,30,35,40,50):
        # Keep the two previous extrema. Include both other profiles.
        trial=[case(i,j,ac,75,1.05) for i,j in product((7,0),range(4))]
        print('screen',ac,sum(r['within'] for r in trial),
              min(r['trough_V'] for r in trial),max(r['winding_A'] for r in trial),flush=True)
        rows.extend(trial)
    return rows


def run(folder):
    e=h.REV/'evidence'
    prev=json.loads((e/'heater-edges.json').read_text())
    orig=h.LOADS[:]
    h.LOADS[:]=prev['loads']
    try:
        for z in prev['cases'][::128]:
            y=h.simulate(z['load'],z['profile'],47000,(z['ac_mohm'],z['dc_mohm']),z['multiplier'])
            assert y['hash']==z['hash'] and abs(y['trough_V']-z['trough_V'])<1e-6
        options=initial()
        (folder/'trench-doubler.json').write_text(json.dumps(options))
        def merit(ac):
            group=[r for r in options if r['ac_mohm']==ac]
            return min(min(r['trough_V']-9,4-r['winding_A']) for r in group)
        # Weight 0.10 V as much as 0.10 A for selecting points to retest.
        best=max(sorted({r['ac_mohm'] for r in options}),key=merit)
        warm=[]
        for a,b,scale in product((best-5,best,best+5),(25,75),(1,1.05)):
            run=[case(i,j,a,b,scale) for i,j in product(range(len(h.LOADS)),range(4))]
            print('range',a,b,scale,sum(r['within']for r in run),
                  min(r['trough_V'] for r in run),max(r['winding_A'] for r in run),flush=True)
            warm.extend(run)
            (folder/'trench-warm.json').write_text(json.dumps(warm))
        verified=[]
        for key,method in [('winding_A',max),('peak_A',max),('trough_V',min),
                           ('ripple_A',max),('leg_high_V',max)]:
            r=method(warm,key=lambda v:v[key])
            verified.append(dict(name=key,coarse=r,fine=case(r['load'],r['profile'],
                         r['ac_mohm'],r['dc_mohm'],r['multiplier'],5e-6)))
        out=dict(hardware_verified=False,loads=h.LOADS[:],profiles=h.PROFILES,
            scope='Cold voltage is +0.10 V per diode from the 25 C maximum. Use full 100 V leakage at lower reverse voltage. No startup, hardware, or flashover qualification.',
            source=sha256((e/'heater-edges.json').read_bytes()).hexdigest(),
            part="STPST10H100SF",source_url="https://www.st.com/resource/en/datasheet/stpst10h100.pdf",
            inputs=PARAMS,options=options,center_mohm=best,cases=warm,refined=verified)
        assert len(warm)==672
        (e/'trench-heater.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    finally:
        h.LOADS[:]=orig


if __name__=='__main__':run(Path(sys.argv[1]))
