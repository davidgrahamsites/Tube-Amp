"""Read the channel, explicit dark path and displacement at the same time on a selected replay."""
from unittest.mock import patch
import numpy as np
import json
from watch_cases import cases,run,g

def selected():
    for i,(tag,p) in enumerate(cases()):
        if tag in ('voltage','charged','empty'):yield i,p
    yield 'weak',dict(count=6,fast=True,gap=True,logic_us=8.055,extra=True,event='boot',weak=True,
                      oc=True,limit=2.,corner=0,od=0.,ms=3.)
def audit(i,p):
    cmd=g.sp.cmd
    m={}
    def save(line):
        if line.startswith('save '):line+=' @cstray[i] @bdark[i]'
        if line=='destroy all':
            def v(n):return np.asarray(g.sp.vector(n))
            t=v('time')
            channel=v('i(vsw)')
            dark=v('@bdark[i]')
            cap=v('@cstray[i]')
            total=(v('v(load)')-v('v(pre)'))/646
            error=total-channel-dark-cap
            m['balance_A']=float(max(abs(error)))
            m['dark_error_A']=float(max(abs(dark-1e-4*np.tanh((550-v('v(aftercut)'))/.5))))
            m['peak_displacement_A']=float(max(abs(cap)))
            def point(k):
                return dict(t_s=float(t[k]),channel_A=float(channel[k]),dark_A=float(dark[k]),
                            displacement_A=float(cap[k]),port_A=float(total[k]))
            if i=='weak':
                on=t>150e-6
                m.update(weakest_bias_V=float(min(-v('v(neg)')[on])),max_gate_V=float(max(v('v(control)'))),
                        min_permission=float(min(v('v(lat)')[on])))
            else:
                off=np.flatnonzero(abs(channel)>=1e-4)[-1]+1
                m['off']=point(off)
                m['after150']=point(np.searchsorted(t,t[off]+150e-6))
                m['last']=point(-1)
        return cmd(line)
    with patch.object(g.sp,'cmd',save):r=run(p)
    print(i,r['open_us'],m,flush=True)
    return dict(id=i,actual=r,readings=m)

if __name__=='__main__':
    out=[audit(i,p)for i,p in selected()]
    (g.E/'ports.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
