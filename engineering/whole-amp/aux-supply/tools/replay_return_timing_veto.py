"""Run one backed TPS3780A transient and extract crossings from saved voltages."""
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import spice_runtime as spice


def cross(t, v, threshold, start, rising=False):
    previous, following = v[:-1], v[1:]
    edge = ((previous < threshold) & (following >= threshold) if rising
            else (previous > threshold) & (following <= threshold))
    indices = np.flatnonzero(edge & (t[1:] >= start))
    if not len(indices):
        raise ValueError("Expected threshold crossing was missing")
    i = indices[0]
    return float(t[i]+(t[i+1]-t[i])*(threshold-v[i])/(v[i+1]-v[i]))


def run(cfg):
    h=cfg["max_us"]
    deck=(cfg["deck"].replace('.lib "', '.include "').split('.meas TRAN')[0]
          .replace('.tran 0 4.3m 0', f'.tran {h}u 4.3m 0'))
    fault=cfg["fault"]
    deck+='\n.options '+cfg["options"]+'\n.save v(rail) v(good) v(sa) v(sb) v(ok)'
    if fault=="status_open":
        deck+=' v(contact)'
    spice.load(deck+'\n.end')
    spice.cmd('run')
    t=np.asarray(spice.vector('time'))
    if abs(t[-1]-.0043)>1e-9:
        return dict(complete=False,last_s=float(t[-1]),diagnostic=spice.logs[-2:])
    read=lambda node:np.asarray(spice.vector('v('+node+')'))
    ok, rail=read("ok"), read("rail")
    if fault=="control":
        vals=dict(permission_min=float(min(ok[(t>=.00199)&(t<=.00399)])),timing=float(np.interp(.003,t,rail)))
    else:
        source="contact" if fault=="status_open" else ("good" if fault=="status" else "rail")
        s=cross(t,read(source),cfg["threshold"],.00199)
        pin=read("sb" if fault.startswith("status") else "sa")
        f=cross(t,pin,1.188,.00199)
        c=cross(t,ok,1.5,.00199)
        vals=dict(before=float(np.interp(.00199,t,ok)),fault=float(np.interp(.00399,t,ok)),
                  after=float(np.interp(.00429,t,ok)),source_trip=s,sense_trip=f,clear=c,
                  restored=cross(t,ok,3.5,.00399,True),rail_at_clear=float(np.interp(c,t,rail)))
    return dict(complete=True,measures=vals,points=len(t),last_s=float(t[-1]))


if __name__=="__main__":
    print(json.dumps(run(json.load(sys.stdin)),allow_nan=False))
