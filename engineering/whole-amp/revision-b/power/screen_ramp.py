"""Compare a finite current rise in the requested screen path. No trip setting changes."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import numpy as np
import socket_actions as actions
from socket_actions import E,read,sha,scr

BUILD=scr.build
POWER=scr.dissipation


def finite(deck,timing,command):
    """Linearize the load seen by the bank during the 1 us transition only."""
    original=BUILD(deck,timing,command)
    delay,r1,r2,drop=scr.TIMES[timing]
    rs=r1+r2
    end=command+delay
    start=end-1.e-6
    point=next(r for r in original.splitlines() if r.startswith("Vrequest "))
    # Place a time point every 10 ns. The numerical circuit includes 10 fF
    # at the resistor midpoint. A step in voltage there carries real model current.
    points=" ".join(f"{start+i*1.e-8:.12f} {i/100:.2f}" for i in range(101))
    param=f"Bauxdump scr_off 0 I=max(0,V(scr_off)-{drop})*V(dump_on)/.1"
    assert original.splitlines().count(param)==1
    u="min(1,max(0,V(dump_on)))"
    branch=f"Bauxdump scr_off 0 I=max(0,V(scr_off)-{drop})*{u}/(.1+{rs}*(1-{u}))"
    revised=original.replace(point,"Vrequest dump_on 0 PWL(0 0 "+points+")").replace(param,branch)
    assert revised.replace(branch,param).replace("Vrequest dump_on 0 PWL(0 0 "+points+")",point)==original
    for a in np.linspace(0.,1.,201):
        g=a/(.1+rs*(1-a))
        assert abs(g/(1+rs*g)-a/(rs+.1))<1.e-15
    return revised


def measure(t,w,at,timing):
    # Preserve every original switch, current and timing test.
    data=POWER(t,w,at,timing)
    delay,r1,r2,drop=scr.TIMES[timing]
    a=w['dump_on']
    v=w['scr_off']
    i1=(w['screen_mon']-w['dump_middle'])/r1
    i2=(w['dump_middle']-v)/r2
    j=(w['screen_mon']-v)/(r1+r2)
    mid=abs(j-i2)
    start=at+delay-1.e-6
    use=(t>start+1.e-11)&(t<at+delay-1.e-11)
    assert sum(use)>=99
    assert min(a[use])>=0 and max(a[use])<=1.
    device=np.maximum(v-drop,0.)*a/(.1+(r1+r2)*(1.-a))
    err=abs(i2-device-1.e-4*np.clip(v,0.,1.))
    assert max(err[use])<1.e-4,max(err[use])
    def energy_begin(s):
        x,y=actions.loss.cut(t,s,start,at+delay)
        return float(np.trapezoid(y,x))
    data['edge']=dict(samples=int(sum(use)),peak_pair_error_A=float(max(mid)),
        peak_device_error_A=float(max(err[use])),peak_intermediate_A=float(max(abs(i1-i2))),
        first_resistor_J=energy_begin(r1*i1**2),second_resistor_J=energy_begin(r2*i2**2),
        device_J=energy_begin(v*device),ramp_us=1.,
        peak_resistor_2_W=float(max(r2*i2[use]**2)))
    return data


def run(folder,i,cut,timing,step,preview=False):
    assert timing in scr.TIMES
    p=E/f'pin-ramp-{i}-{cut}-{timing}-{step:g}.json'
    if p.is_file() and not preview:
        data=read(p)
        assert data['hashes'][Path(__file__).name]==sha(__file__)
        return data
    with TemporaryDirectory(dir=folder) as scratch, patch.object(actions,'E',Path(scratch)), \
          patch.object(scr,'build',finite),patch.object(scr,'dissipation',measure):
        data=actions.run(folder,i,cut,timing,step,preview)
    if preview:return data
    data['hashes'][Path(__file__).name]=sha(__file__)
    data['edge_model']='1 us linear rise in total branch conductance. Same endpoints and 100 uA parallel term. Compare the edge response separately. The physical gate transient is unknown.'
    tmp=p.with_suffix('.pending')
    tmp.write_text(json.dumps(data,allow_nan=False,indent=1)+'\n')
    tmp.replace(p)
    return data


if __name__=='__main__':
    errors=[]
    for spec in sys.argv[2:]:
        i,cut,timing,us=spec.split(':')
        try:
            result=run(Path(sys.argv[1]),int(i),int(cut),timing,float(us.rstrip('P')),us.endswith('P'))
        except (AssertionError,ValueError) as err:
            import traceback
            traceback.print_exc()
            errors.append(spec)
            continue
        if isinstance(result,str):print(spec,result,flush=True)
        else:print(spec,result['complete'],result['comparison']['dump']['edge'],flush=True)
    if errors:raise SystemExit('Rejected '+str(errors))
