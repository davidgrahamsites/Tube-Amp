"""Audit the two time-domain builds and preserve their full port and stress comparisons."""
from pathlib import Path
from hashlib import sha256
import sys
import json
import math
import wet_port as port
from wet_port import NODES,CAPS,STIMULUS,transfer,change,spread,last_cycle,sine

HERE=Path(__file__).resolve().parent
E=HERE.parent/'evidence'
ARCH=('arm64','x86_64')
TESTS=('coarse','fine','half','stress')


def read(path):return json.loads(path.read_bytes())
def sha(path):return sha256(path.read_bytes()).hexdigest()
def key(x):return x['f_Hz'],x['command_V'],x['mode'],x['short']


def fetch(folder):
    rows={}
    raw={}
    inputs={}
    for arch in ARCH:
        for job in TESTS:
            path=folder/f'wet-settled-{arch}-{job}.json'
            d=read(path)
            assert not d['hardware_verified'] and not d['release']
            raw[path.name]=sha(path)
            if not inputs:inputs=d['inputs']
            assert inputs==d['inputs']
            assert d['mode']==job and d['arch']==arch
            assert len(d['runs'])==(16 if job=='stress' else 22)
            for q in d['runs']:
                k=arch,job,*key(q)
                assert k not in rows
                assert abs(q['idle_s']-.0014)<1.e-12 and q['samples']>=q['steps']*8
                assert q['steps']==(200 if job=='coarse' else 400)
                level=q['command_V']
                assert q['mode']=='command' or level==3.75 or q['mode']=='test'
                assert q['f_Hz']in (1000,20000) and level in (3.75,4.995,5)
                if job=='stress':
                    assert abs(q['amplitude']/math.sqrt(2)-STIMULUS[q['mode']])<1.e-12
                assert abs(q['idle']['estimated']-q['idle']['control'])<1.e-9
                rows[k]=q
    assert inputs['wet_tone.py']==sha(HERE/'wet_tone.py') and inputs['loss-wet.json']==sha(E/'loss-wet.json')
    assert len(rows)==164
    return rows,inputs,raw


def simple(a):
    return {n:[q.real,q.imag]for n,q in a.items()}


def ports(rows,gain_limit,output_limit,bias):
    trials=[]
    for (arch,job,hz,dc,mode,closed),r in rows.items():
        if mode=='test' or closed or job=='stress':continue
        t=rows[arch,job,hz,dc,'test',False]
        v=rows[arch,job,hz,dc,mode,True]
        scale=STIMULUS[mode]
        y,z,w=map(transfer,(r,t,v))
        prediction=change(y,z)
        error=scale*spread(prediction,w)
        gain=abs(y['out'])
        reference=bias[dc]['gain'] if mode=='source' and hz==1000 else None
        cycle=scale*max(last_cycle(r),last_cycle(v))
        trials.append(dict(arch=arch,study=job,f_Hz=hz,command_V=dc,mode=mode,open=simple(y),
             test_ohm=simple(z),predicted=simple(prediction),shunted=simple(w),gain=gain,reference=reference,
             gain_within=None if reference is None else abs(gain-reference)<gain_limit,
             error_V=error,within=error<output_limit,three_cycle_spread_V=cycle,
             three_cycle_impedance_ohm=last_cycle(t)))
    assert len(trials)==48
    return trials


def stress(rows):
    out=[]
    for (arch,job,hz,dc,mode,closed),r in rows.items():
        if job!='stress':continue
        small=rows[arch,'fine',hz,dc,mode,closed]
        gain=transfer(r)
        signal=port.phasor(r,'out')
        rms=r['cycles'][-1]['out']['rms']
        ratio=abs(signal)/math.sqrt(2)
        # Includes offset drift, harmonics and numerical integration error. Not a THD measurement.
        drift=abs(gain['out']-transfer(small)['out'])*STIMULUS[mode]
        trial=dict(arch=arch,mode=mode,command_V=dc,f_Hz=hz,short=closed,output_fundamental_V=ratio,
            output_rms_V=rms,vs_linear_V=drift,cycle_V=last_cycle(r)*STIMULUS[mode],
            outside_command=mode=='command' and dc+r['amplitude']>5,
            control_mean_A=r['cycles'][-1]['control']['mean'])
        for name in CAPS:
            d=sine(r,name)
            d['last_three_W']=[a[name]['i_rms_A']**2*.1 for a in r['cycles']]
            d['extrapolated_W']=sine(small,name)['trial_W']*(r['amplitude']/small['amplitude'])**2
            trial[name]=d
        out.append(trial)
    assert len(out)==32
    return out


def differences(rows,sel):
    results=[]
    for (a,j,hz,dc,m,load),r in rows.items():
        if sel=='arch':
            if a!=ARCH[0]:continue
            t=rows[ARCH[1],j,hz,dc,m,load]
            assert t['deck_sha256']==r['deck_sha256']
        else:
            if j!=sel:continue
            t=rows[a,'fine',hz,dc,m,load]
        d=spread(transfer(r),transfer(t))
        results.append(dict(job=j,arch=a,f_Hz=hz,command_V=dc,mode=m,short=load,delta=d,
             delta_V=None if m=='test' else d*STIMULUS[m]))
    return results


def audit(rows,bias):
    ans=[]
    for level in [3.75,4.995,5]:
        qs=[r['idle']for r in rows.values()if r['command_V']==level]
        vals=[q['control']for q in qs]
        kcl=max(abs(q['control']-q['estimated'])for q in qs)
        assert kcl<1.e-9
        if level==3.75:assert max(abs(v-bias[level]['control_A'])for v in vals)<1.e-9
        else:assert max(map(abs,vals))<1.e-9
        ans.append(dict(level_V=level,count=len(qs),prior_A=bias[level]['control_A'],
          min_A=min(vals),max_A=max(vals),max_KCL_A=kcl))
    return ans


def run(folder):
    port.test_change()
    old=E/'wet-ripple.json'
    base=read(old)
    bias={q['command_V']:q for q in read(E/'loss-wet.json')['rows']}
    data,source,raw=fetch(folder)
    trial=ports(data,base['calibration_check'],base['load_check_V'],bias)
    comparisons={k:differences(data,k) for k in ('coarse','half','arch')}
    volts=[max(x['delta_V']or 0 for x in v) for v in comparisons.values()]
    cycles=stress(data)
    gain=[q['gain'] for q in trial if q['reference'] is not None]
    print('wet_compare.py',len(data),'errors',max(q['error_V'] for q in trial),
      'outside',sum(not q['within'] for q in trial),'gain',min(gain),max(gain),'deltas',volts,flush=True)
    for c in CAPS:
        print(c,max(max(q[c]['last_three_W']) for q in cycles),flush=True)
        assert base['independent'][c]['series_ohm']==.1
    assert len(base['rejected'])==8
    result=dict(original_failures=base['rejected'],calibration_check=base['calibration_check'],
        load_check_V=base['load_check_V'],inputs=source,raw_sha256=raw,
        audit_inputs={p.name:sha(p) for p in (old,Path(__file__),Path(port.__file__))},
        count=len(data),idle=audit(data,bias),small_signal=trial,
        comparisons=comparisons,stress=cycles,hardware_verified=False,release=False,
        note='Use the settled 1 kHz and 20 kHz comparisons for these ports only. Report real and imaginary parts per input volt or ampere. Keep a separate direct 1 V RMS audio or 10 mV RMS command. Flag excursions above the 5 V command range. At 0.1 ohm each, capacitor heat is an ESR sensitivity. Preserve all eight original frequency sweep failures. No change to the bias, trim, heat or calibration records.')
    path=E/'wet-settled.json'
    if '--check'in sys.argv:assert read(path)==result
    else:path.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
