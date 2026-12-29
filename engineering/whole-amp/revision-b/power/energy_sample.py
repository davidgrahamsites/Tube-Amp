"""Retain voltages and choke current at the common endpoint of the 40 ms cases."""
from pathlib import Path
import json
import sys
import numpy as np
import contact_screen as base
from contact_screen import j,source,read,sha,close,E,gate

SPECS=tuple(s for s in base.SPECS if s.endswith('17.5'))
NODES=('b_main','b_screen','b_pre','b_early','screen_mon','post_cut','choke','xpre.cin','href')
CARDS=('C29 b_main 0 56u','C30 b_main 0 56u','C26 b_screen 0 50u','Cmonitor screen_mon 0 3.3e-07',
       'C25 b_pre 0 50u','C13 b_pre 0 50u','C12 b_early 0 50u','Rch b_main choke 75','Lch choke b_screen 8',
       'Ccutpar b_screen post_cut 1n','CIN CIN OUT 1e-07')


def path(spec):
    return E/('pin-energy-'+spec.replace(':','-')+'.json')


def prepare(folder,spec):
    assert spec in SPECS
    d,ref,names,meta=base.prepare(folder,spec)
    old=base.output(spec)
    record=read(old)
    assert all(record[k]==v for k,v in meta.items())
    for v in CARDS:assert d.splitlines().count(v)==1,v
    files=[old,Path(__file__),Path(base.__file__),Path(j.__file__),E/'grid-contact.json']
    key=dict(release=False,hardware_verified=False,spec=spec,line_V=meta['line_V'],fault=meta['fault'],
      step_us=meta['step_us'],fixture=meta['fixture'],command_s=meta['command_s'],end_s=meta['command_s']+.18,
      hashes={p.name:sha(p) for p in files},scope='Add storage probes only to the original 40 ms opening and 2 ms screen request. No later trajectory is assumed.')
    return d,tuple(dict.fromkeys(names+NODES)),key,record


def solve(folder,spec,preview):
    d,names,meta,ref=prepare(folder,spec)
    file=path(spec)
    if preview:return meta['fixture']
    if file.exists():
        z=read(file)
        assert all(z[k]==v for k,v in meta.items())
        return z
    solver=source.bias.hold.SP
    solver.logs.clear()
    solver.load(d)
    print('energy_sample.py',spec,meta['end_s'],flush=True)
    try:
        solver.cmd('option itl4=300')
        solver.cmd('save '+' '.join('v('+n+')' for n in names)+' i(vline) i(v.xpre.vrevd) i(lch)')
        step=meta['step_us']*1.e-6
        solver.cmd(f"tran {step} {meta['end_s']} 0 {step}")
        t=np.array(solver.vector('time'))
        close(float(t[-1]),meta['end_s'])
        assert np.all(np.diff(t)>0) and max(np.diff(t))<step*1.0001
        w={n:np.array(solver.vector('v('+n+')')) for n in names}
        ih=np.array(solver.vector('i(lch)'))
        il=np.array(solver.vector('i(vline)'))
    finally:
        solver.cmd('destroy all')
        solver.cmd('remcirc')
    assert all(len(v)==len(t) and np.isfinite(v).all() for v in [ih,il,*w.values()])
    assert len(t)==ref['observed']['samples']
    assert source.floor.check(d,t,w)==ref['prior']
    assert source.clocks(t,w)==ref['phases']
    assert j.ramp.measure(t,w,meta['command_s'],'slow')==ref['dump']
    assert j.actions.trip.assess(t,w,meta['command_s'],True)==ref['cutoff']
    voltage={k:float(w[k][-1]) for k in NODES}
    close(voltage['b_main'],ref['observed']['B_end_V'])
    close(voltage['b_screen'],ref['cutoff']['screen_end_V'])
    last=t>=t[-1]-.1
    node=(w['b_main']-w['choke'])/75.
    err=float(max(abs(node[last]-ih[last])))
    assert err<1.e-5,err
    assert max(abs(il[last]))<1.e-5
    result=dict(**meta,voltage_V=voltage,choke_A=float(ih[-1]),last_100ms_peak_A=float(max(abs(ih[last]))),
        primary_peak_last_100ms_A=float(max(abs(il[last]))),samples=len(t),branch_error_A=err)
    tmp=file.with_suffix('.pending')
    tmp.write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
    tmp.replace(file)
    return result


if __name__=='__main__':
    for spec in sys.argv[2:]:
        r=solve(Path(sys.argv[1]),spec.rstrip('P'),spec.endswith('P'))
        if isinstance(r,str):print(spec,r)
        else:print(spec,r['voltage_V'],r['choke_A'],flush=True)
