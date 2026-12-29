"""Use the verified T05-H linear model and add closed-loop stimulus and current probes."""
from pathlib import Path
import sys
import json
import argparse

HERE=Path(__file__).resolve().parent
PREV=HERE.parent/'feedback-recheck'
paths=sys.path[:]
try:
    sys.path.insert(0,str(PREV))
    import probe as p
finally:
    sys.path[:]=paths
assert Path(p.__file__).resolve()==PREV/'probe.py'
h,ti,sp,np=p.h,p.ti,p.sp,p.np
H=(499,499,2.2)


def deck(parts,area,state,values,factors=(1,1,1),bypass=0):
    d=h.fixture(parts,area,state,factors=tuple(v*k/r for v,k,r in zip(values,factors,H)))
    assert 'R17 MID_RAW BIAS5 10000' in d
    if bypass:
        d.append(f'Cextra BIAS5 0 {bypass}p')
    return d


def pulse(d,lib,signal,ns=40):
    """Drive the offset or the source side of the actual 10 kΩ resistor."""
    assert signal in ('A','B','bias')
    if signal=='bias':
        # Preserve the R1/R2/C2 driving impedance. Shift only the feed into R17.
        feed='R17 MID_RAW BIAS5 10000'
        assert d.count(feed)==1
        d=[s.replace(feed,'R17 bias_source BIAS5 10000') for s in d]
        d.append('Vbias bias_source MID_RAW PWL(0 0 1u 0 1.02u 10m)')
        net,_=p.circuit(d,lib,stimulus='bias')
        out='eqmid'
    else:
        net,out=p.circuit(d,lib,signal,'step')
    # Keep both feedback paths closed. Meter current out of U1 pin 7.
    marker='VA 0 EQMID TLV9152'
    assert net.count(marker)==1
    net=net.replace(marker,'VA 0 pin7 TLV9152\nVmeter pin7 EQMID 0')
    ti.load(net)
    sp.cmd('save i(vmeter) '+' '.join(f'v({n})' for n in ti.NODES))
    sp.cmd(f'tran {ns}n 161u 0 {ns}n')
    t=np.array(sp.vector('time'))
    assert t[0]==0 and abs(t[-1]-.000161)<1e-12
    v={n:np.array(sp.vector(f'v({n})')) for n in ti.NODES}
    ti.verify_dc({n:a[0] for n,a in v.items()})
    cur=np.array(sp.vector('i(vmeter)'))*1e6
    ti.clear()
    r=h.analysis.step(t,v[out])
    r.update(pin7_idle_uA=float(cur[0]),pin7_max_uA=float(max(cur)),
             pin7_min_uA=float(min(cur)),pin7_max_change_uA=float(max(abs(cur-cur[0]))),
             pin5_peak_mV=float(max(v['bias5']-v['bias5'][0])*1e3),
             eq_out_peak_mV=float(max(v['eq_out']-v['eq_out'][0])*1e3))
    return r


def source_files(*names):
    paths=h.sources()
    files=[PREV/'evidence/nominal.json',PREV/'evidence/corners.json',HERE/'fixture.py']
    files.extend(HERE/n for n in names)
    paths.update({str(f.relative_to(h.g.WHOLE)):h.digest(f) for f in files})
    return paths


def script(run,name):
    if not __debug__:
        raise ValueError('Turn on assertions')
    ap=argparse.ArgumentParser()
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--save',action='store_true')
    mode.add_argument('--check',action='store_true')
    ap.add_argument('--model',type=Path)
    args=ap.parse_args()
    parts,area,old=h.evidence()
    lib,sha=ti.model(args.model)
    assert old['TI']['sha256']==sha
    result=p.normalize(dict(hold=True,release=False,hardware_verified=False,TI=old['TI'],
                       **run(parts,area,lib)))
    where=HERE/'evidence'/(name+'.json')
    if args.save:
        where.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    else:
        assert h.read(where)==result,where
    print('Verified',name,flush=True)

