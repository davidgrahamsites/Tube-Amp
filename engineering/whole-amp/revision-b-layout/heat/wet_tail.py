"""Compare one-sided dry-end command probes and restore the external input branch."""
import json
import sys
from pathlib import Path
import numpy as np
import wet_spectrum_check as check
from wet_spectrum_check import HERE,E,sha,read,peak,FREQ
from wet_spectrum import Y,ZoomFFT,load_error

SOURCE=E/'wet-pulse.npz'
PROBE=E/'wet-pulse.json'
SINE=E/'wet-settled.json'
REPORT=E/'wet-tail.json'
ARCHES=check.BUILDS
LEVELS=(4.995,5.)
STOPS=(.0006,.001,.002,.003,.004,.005)
SCALE=check.SCALE['command']


def recover(trace,shape,dt,t,source):
    # The previously restored source is A*Y/(Y+A_i). Reuse it without
    # dividing by vanishing dry-end output or reusing the old command transfer.
    n=round((t+10.e-6)/dt)+1
    assert n<=len(shape) and len(FREQ)==1000
    fft=ZoomFFT(n,[20.,20000.],m=len(FREQ),fs=1/dt,endpoint=True)
    norm=fft(shape[:n])
    assert min(abs(norm))*dt>1.e-5
    h=fft(trace[:5,:n])/norm[None,:]
    h[4]*=-1
    v=h[:4]-source*(h[4]/Y)[None,:]
    # Check the zoom FFT against direct complex integration at three exact bins.
    sample=np.arange(n)*dt
    worst=0.
    for i in (0,49,999):
        basis=np.exp(-2j*np.pi*FREQ[i]*sample)
        z=(np.einsum("ij,j->i",trace[:5,:n],basis))/(np.einsum("i,i->",shape[:n],basis))
        z[4]*=-1
        worst=max(worst,float(np.max(abs(h[:,i]-z))))
    assert worst<1.e-7 and np.isfinite(v).all()
    return v,worst


def load(folder,arch,dc,closed,table):
    file=folder/f'wet-decay-{arch}-{dc:g}-{int(closed)}.npz'
    with np.load(file,allow_pickle=False)as f:
        assert (str(f['arch']),float(f['dc']),bool(f['closed']))==(arch,dc,closed)
        step=float(f['dt'])
        w=f['response']
        drive=f['source']
        assert step==2.e-7 and w.shape==(2,6,len(drive))
        assert abs(sum(drive)*step-14.e-6)<1.e-12
        stamp=json.loads(str(f['inputs']))
        for k,v in stamp.items():assert sha((HERE if k.endswith('.py')else E)/k)==v
        decks=f['decks'].tolist()
    tag=f'{arch}_{dc:g}_coarse_source_{int(closed)}'
    cases={}
    worst=0.
    for index,trace in enumerate(w):
        for stop in STOPS:
            h,err=recover(trace,drive,step,stop,table[tag])
            cases[index,stop]=h
            worst=max(err,worst)
    return cases,dict(path=file.name,sha256=sha(file),step_s=step,decks=decks,dependencies=stamp,
               max_check=worst,tail_per_V=np.max(abs(w[:,:4,-500:]),axis=(1,2)).tolist())


def compare(array,other):
    per_port=np.maximum(*[abs(array['command',s]-other['command',s]) for s in (False,True)])*SCALE
    return dict(maximum=peak(per_port.max(axis=0)),out=peak(per_port[0]))


def assemble(folder):
    original=read(PROBE)
    assert sha(SOURCE)==original['outline'] and original['count']==180
    assert original['inputs'][SINE.name]==sha(SINE)
    for k,v in original['inputs'].items():assert sha((HERE if k.endswith('.py')else E)/k)==v
    sine=read(SINE)
    rows=[]
    library={}
    past={}
    raw=[]
    prior={}
    with np.load(SOURCE,allow_pickle=False)as table:
        for arch in ARCHES:
            for dc in LEVELS:
                item={}
                old={}
                for closed in (False,True):
                    by_time,record=load(folder,arch,dc,closed,table)
                    raw.append(record)
                    if (dc,closed) in prior:assert prior[dc,closed]==record['decks']
                    prior[dc,closed]=record['decks']
                    for setting,h in by_time.items():
                        item.setdefault(setting,{})['command',closed]=h
                    old['command',closed]=table[f'{arch}_{dc:g}_coarse_command_{int(closed)}']
                for mat in item.values():mat['test',False]=table[f'{arch}_{dc:g}_coarse_test_0']
                library[arch,dc]=item
                past[arch,dc]=old
    for (arch,dc),cases in library.items():
        cross=library[ARCHES[1-ARCHES.index(arch)],dc]
        for i in range(2):
            key=i,STOPS[-1]
            full=cases[key]
            tail={f'{round(t*1000,1):g}':compare(full,cases[i,t])for t in STOPS[:-1]}
            shunt=peak(load_error(full,'command').max(axis=0))
            under=shunt['value']<sine['load_check_V']
            caps=check.probes(full,'command')
            # Preserve the original display scale. A one-sided pulse itself is 50 or 100 µV.
            anchors=check.anchors(full,arch,dc,'command',sine)
            row=dict(arch=arch,dc_V=dc,perturbation_uV=100/(i+1),shunt_V=shunt,shunt_within=under,
                anchor_V=anchors,tail_difference_V=tail,prior_difference_V=compare(full,past[arch,dc]),
                architecture_difference_V=compare(full,cross[key]),amplitude_difference_V=compare(full,cases[1-i,key[1]]),
                capacitors=caps)
            rows.append(row)
            print('wet_tail.py',arch,dc,i,'shunt',shunt['value'],'direct',anchors,
                 'tail 1,4',*[tail[k]['maximum']['value'] for k in ('1','4')],flush=True)
    deps=[PROBE,SOURCE,SINE,Path(__file__),*[HERE/(n+'.py') for n in
             ('wet_decay','wet_spectrum','wet_spectrum_check','wet_tone','wet_pulse')]]
    return dict(inputs={p.name:sha(p)for p in deps},records=rows,raw=raw,base_count=3*len(raw),scale_V=SCALE,
           sample_count=len(FREQ),steps_s=STOPS,criterion_V=sine['load_check_V'],
           method='Use two negative command steps against the same quiet run. Retain all four node voltages. Restore the isolated 1 µF input branch with the saved source transfer. A 10 mV comparison is a normalization only. Do not drive past 5 V or infer a full-scale sine at the endpoint.',
           release=False,hardware_verified=False)


if __name__=='__main__':
    product=assemble(Path(sys.argv[1]))
    if '--check'in sys.argv:assert read(REPORT)==json.loads(json.dumps(product))
    else:REPORT.write_text(json.dumps(product,indent=1,allow_nan=False)+'\n')
