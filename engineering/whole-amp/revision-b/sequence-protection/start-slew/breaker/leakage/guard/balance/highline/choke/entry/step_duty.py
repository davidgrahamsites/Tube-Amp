"""Measure each contact on native time points and check the two permit windows."""
from math import isclose
import numpy as np


def readings(t,lead,drop,stage,coil_A,frequency,values,after,shift=0,mode="working"):
    rs,rl,rstep=values
    added,first,last=after
    period=1/frequency
    def before(end):
        return (t>=end-period)&(t<end)
    def peak(y,sel):
        return float(np.max(np.abs(y[sel])))
    def pulse(start,open_v,amps):
        v0=peak(open_v,before(start-.006))
        v=peak(open_v,before(start))
        i=peak(amps,(t>=start+.0001)&(t<start+.0001+period))
        return dict(command_V=v0,pre_V=v,post_A=i,limit_W=v*i)
    def stress(v,r):
        y=v*v/r
        ix=t>=shift
        return dict(W=peak(y,ix),J=float(np.trapezoid(y[ix],t[ix])),V=peak(v,ix))
    on=t>=shift
    assert mode in ('working','early','open','weld')
    closure={'working':added,'weld':shift,'early':shift+.006,'open':None}[mode]
    lead_peak=0. if closure is None else peak(lead/.5,t>=closure+(.0001 if mode!='weld' else 0.))
    lead_stress=pulse(closure,lead,lead/.5) if mode=='working' else None
    if mode=='early':
        # No complete cycle before the early forced edge. No valid permit.
        v=peak(lead,on&(t<closure))
        a=peak(lead/.5,(t>=closure+.0001)&(t<closure+.0001+period))
        lead_stress=dict(command_V=None,pre_V=v,post_A=a,limit_W=v*a)
    results=[lead_stress,pulse(first,drop,stage/rstep),pulse(last,drop,drop/.5)]
    out=[stress(drop-lead,rs),stress(lead,rl),stress(stage,rstep)]
    return dict(contacts=results,resistors=out,
                stage_peaks=[peak(coil_A,on&(t>=a)&(t<b)) for a,b in
                             zip((shift,added,first,last),(added,first,last,t[-1]+.1))],
                peak_K0_A=lead_peak,final_volts=drop[-1])
