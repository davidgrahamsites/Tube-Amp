"""Compare package-specific rectifier losses and rehearse mixed tolerances at low mains.

Keep the heater doubler separate from the auxiliary bridge. No board data or commands.
"""
from hashlib import sha256
from itertools import product
import json
from math import sqrt
from pathlib import Path
import sys
from unittest.mock import patch
import numpy as np

import trench_heater as base

h=base.h
E=h.REV/'evidence'
SF='STPST10H100SF'
SB='STPST10H100SB'
MODEL={
    SF:dict(url='https://www.st.com/resource/en/datasheet/stpst10h100.pdf',package='PSMC',
            Vf={'cold':(.690,.800),'125C':(.520,.620),'typ':(.460,.565)},power=(.42,.02),jc=1.25),
    SB:dict(url='https://www.st.com/resource/en/datasheet/stpst10h100sb.pdf',package='DPAK',
            Vf={'cold':(.705,.815),'125C':(.530,.625),'typ':(.470,.570)},power=(.435,.019),jc=.7)}
# Keep the maximum leakage even at the typical hot drop. Do not mix current ratings.
LEAK={'cold':26e-6,'125C':.0135,'typ':.0135}
def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def fixture(n,over,temp,winding,cap,esr,part,corner,ac,dc,scale):
    params=MODEL[part]['Vf'][corner]
    selected='cold' if corner=='cold' else '125C'
    profile=(temp,winding,cap,esr,selected)
    with patch.dict(base.PARAMS,{selected:(*params,LEAK[corner])}),patch.object(
            h,'add_heater_feed',base.substitute(selected)):
        d,node,p,lim=h.fixture(n,.9,over,profile,47000,(ac,dc),scale)
    assert node=='port'
    return d,p,lim


def average(t,wave):
    return float(np.trapezoid(wave,t)/(t[-1]-t[0]))


def half(t,current,vf,part,corner):
    # The source sees the two opposed diodes in alternating half cycles.
    # Reverse leakage is a separate imposed load in the source model.
    forward=np.maximum(current,0.)
    reverse=np.maximum(-vf,0.)
    dc=average(t,forward)
    rms=sqrt(average(t,forward**2))
    offset,slope=MODEL[part]['power']
    calc=offset*dc+slope*rms**2
    fit=average(t,forward*np.maximum(vf,0.))
    loss=average(t,reverse)*LEAK[corner]
    watts=max(calc,fit)+loss
    return dict(avg_A=dc,rms_A=rms,peak_A=float(max(forward)),reverse_V=float(max(reverse)),
        equation_W=calc,integrated_W=fit,reverse_W=loss,dissipation_W=watts,
        max_ja_70_C_W=55/watts,junction_to_case_rise_C=MODEL[part]['jc']*watts)


def one(args,step=20e-6):
    n,over,temp,winding,cap,esr,part,corner,ac,dc,scale=args
    d,p,lim=fixture(*args)
    sp=h.sp
    sp.load(d)
    try:
        sp.cmd("save i(vsense5) v(raw5) v(port) v(centre) v(fac) v(cup) v(clo)")
        sp.cmd(f"tran {step} 1.2 0.99 {step}")
        src=np.asarray(sp.vector('time'))
        assert src[0]<1.1 and src[-1]>1.2-1.e-9,sp.logs[-8:]
        t=np.r_[1.1,src[(src>1.1)&(src<1.2)],1.2]
        def get(name):return np.interp(t,src,sp.vector(name))
        def rms(y):return sqrt(average(t,y**2))
        i,raw,v,acv=get('i(vsense5)'),get('v(raw5)'),get('v(port)'),get('v(fac)')
        center,a,b=get('v(centre)'),get('v(cup)'),get('v(clo)')
        pair=[half(t,i,acv-raw,part,corner),half(t,-i,-acv,part,corner)]
        assert abs(sum(r['rms_A']**2 for r in pair)-rms(i)**2)<1e-9
        ripple=max(rms((raw-a)/esr),rms((center-b)/esr))
        leg=max(max(a-center),max(b))
        return dict(args=args,step_s=step,deck=sha256(d.encode()).hexdigest(),input_W=p,
            line_V=.9*n,over=over,part=part,corner=corner,ac_mohm=ac,dc_mohm=dc,
            trough_V=float(min(v)),winding_A=rms(i),peak_A=float(max(abs(i))),
            ripple_A=ripple,leg_high_V=float(leg),ripple_limit_A=lim,
            max_half_W=max(r['dissipation_W'] for r in pair),diodes=pair,
            within=bool(min(v)>=9 and max(v)<=36 and rms(i)<=4 and ripple<=lim and leg<=16))
    finally:sp.cmd('destroy all')


def run(folder):
    data=json.loads((E/'trench-heater.json').read_text())
    assert data['part']==SF and len(data['cases'])==672
    controls=[]
    for n,over,profile,ac in product((120,220),(True,False),(0,1),(10,20)):
        sample=next(r for r in data['cases'] if r['mains_V']==.9*n and r['over']==over and
            r['profile']==profile and r['multiplier']==1.05 and r['ac_mohm']==ac and r['dc_mohm']==75)
        temp,w,c,r,q=data['profiles'][profile]
        args=[n,over,temp,w,c,r,SF,q,ac,75,1.05]
        deck,p,lim=fixture(*args)
        assert sha256(deck.encode()).hexdigest()==sample['hash']
        controls.append(sample['hash'])
    # Include warm converter overload and quiet operation. Count the switch within the AC path.
    rows=[]
    for part,ac,corner in product((SF,SB),(10,20),('cold','125C','typ')):
        subset=[one([n,over,temp,w,c,r,part,corner,ac,75,1.05])
                for n,over,temp,w,c,r in product((120,220),(False,True),(20,80),(.8,1.2),(.8,1.2),(.003,.045))]
        print(part,ac,corner,len(rows)+len(subset),sum(not r['within'] for r in subset),
              min(r['trough_V'] for r in subset),max(r['winding_A'] for r in subset),flush=True)
        rows.extend(subset)
        (folder/'mixed-heater.json').write_text(json.dumps(rows,allow_nan=False))
    checks=[]
    for part,ac in product((SF,SB),(10,20)):
        group=[r for r in rows if r['part']==part and r['ac_mohm']==ac]
        for k,fn in (('trough_V',min),('winding_A',max),('max_half_W',max),('ripple_A',max)):
            target=fn(group,key=lambda z:z[k])
            checks.append(dict(key=k,base=target,refined=one(target['args'],4e-6)))
    assert len(rows)==768 and len(controls)==16
    result=dict(hardware_verified=False,release=False,package_data=MODEL,
        assumptions='Low mains, 105 percent warm power, max DC loss. Two ST packages. Cold drop is the 25 C maximum plus 100 mV. Typical hot drop is a sensitivity check. No proof of transient or thermal limits.',
        controls=controls,rows=rows,checks=checks,hashes={f.name:sha(f) for f in (Path(__file__),
            Path(base.__file__),Path(h.__file__),E/'trench-heater.json')})
    (E/'trench-mixed.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print('cases',len(rows),'refined',len(checks),flush=True)


if __name__=='__main__':run(Path(sys.argv[1]))
