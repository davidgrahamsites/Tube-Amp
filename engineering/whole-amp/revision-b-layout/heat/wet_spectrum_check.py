"""Audit the reconstructed 20 Hz to 20 kHz wet transfer against the actual sine simulations."""
from pathlib import Path
from hashlib import sha256
import sys
import json
import numpy as np
from wet_spectrum import pair,load_error,FREQ,NAMES,E

HERE=Path(__file__).resolve().parent
BUILDS=('arm64','x86_64')
MODES=('coarse','fine','half')
LEVELS=(3.75,4.995,5.)
SCALE={'source':1.,'command':.01}
PARTS={'C630':(1,0,1.e-11),'C631':(2,3,1.e-9)}


def sha(path):return sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_bytes())


def diff(v,w,port):
    if port=='test':raise ValueError(port)
    return np.maximum(*[abs(v[port,k]-w[port,k])for k in [False,True]]).max(axis=0)*SCALE[port]


def peak(v):
    assert v.shape==FREQ.shape and np.isfinite(v).all()
    i=int(np.argmax(v))
    return dict(value=float(v[i]),Hz=int(FREQ[i]))


def probes(m,port):
    out={}
    for name,(a,b,c) in PARTS.items():
        caps=np.maximum(*[abs(m[port,s][a]-m[port,s][b]) for s in [False,True]])
        i=2*np.pi*FREQ*c*SCALE[port]*caps
        out[name]=dict(peak_A=peak(i),max_loss_W=float(.1*max(i)**2))
    return out


def anchors(m,a,dc,p,ref):
    rows=[q for q in ref['small_signal'] if q['arch']==a and q['study']=='fine'
          and q['command_V']==dc and q['mode']==p]
    assert len(rows)==(2 if dc==3.75 or p=='command' else 0)
    errors=[]
    for row in rows:
        j=row['f_Hz']//20-1
        assert FREQ[j]==row['f_Hz']
        for name,k in [('open',False),('shunted',True)]:
            voltage=np.array([complex(*row[name][n])for n in NAMES])
            errors.append(float(max(abs(voltage-m[p,k][:,j]))*SCALE[p]))
    return max(errors,default=None)


def save_case(tag,m,short,library,ref,start):
    arch,dc,mode=tag
    rows=[]
    for p in SCALE:
        builds=diff(m,library[(BUILDS[1-BUILDS.index(arch)],dc,mode)],p)
        fine=library[arch,dc,'fine']
        steps=diff(m,fine,p)
        shunt=load_error(m,p).max(axis=0)
        tail=diff(m,short,p)
        anchor=anchors(m,arch,dc,p,ref)
        gain=float(abs(m[p,False][0,49]))
        g_check=gain-start[dc]['gain'] if p=='source' else None
        item=dict(arch=arch,dc_V=dc,mode=mode,port=p,gain=gain,original_deviation=g_check,
          shunt_V=peak(shunt),tail_V=peak(tail),fine_delta_V=peak(steps),arch_delta_V=peak(builds),
          anchor_V=anchor,capacitors=probes(m,p),shunt_within=bool(max(shunt)<ref['load_check_V']),
          gain_within=None if g_check is None else abs(g_check)<ref['calibration_check'])
        rows.append(item)
    return rows


def run(folder):
    tone=E/'wet-settled.json'
    base=E/'loss-wet.json'
    ref=read(tone)
    start={v['command_V']:v for v in read(base)['rows']}
    paths=[tone,base,Path(__file__)]+[HERE/(n+'.py') for n in ('wet_tone','wet_pulse','wet_spectrum')]
    hashes={p.name:sha(p)for p in paths}
    models={}
    short={}
    info={}
    raw={}
    arrays={}
    for arch in BUILDS:
        for dc in LEVELS:
            for mode in MODES:
                key=(arch,dc,mode)
                mat,meta=pair(folder,*key)
                shrink,_=pair(folder,*key,cut=.6)
                for d in meta:
                    sig=d['input_sha256']
                    assert len(sig)==3 and all(hashes[n]==val for n,val in sig.items())
                    assert len(d['decks'])==2
                    raw[d['file']]=sha(folder/d['file'])
                models[key]=mat
                short[key]=shrink
                info[key]=meta
                if arch==BUILDS[-1]:
                    prior=info[BUILDS[0],dc,mode]
                    assert [r['decks']for r in prior]==[r['decks']for r in meta]
                for (p,closed),v in mat.items():
                    name=f'{arch}_{dc:g}_{mode}_{p}_{int(closed)}'
                    assert v.shape==(4,1000) and np.isfinite(v).all()
                    arrays[name]=v
            print('wet_spectrum_check.py',arch,dc,'done',flush=True)
    assert len(raw)==len(arrays)==90
    data=[]
    for key,m in models.items():
        data.extend(save_case(key,m,short[key],models,ref,start))
    assert len(data)==36
    def stats(points):
        return {k:max(r[k]['value']for r in points)for k in ('shunt_V','tail_V','fine_delta_V','arch_delta_V')}
    final=[q for q in data if q['mode']=='fine']
    assert len(final)==12
    filename=E/'wet-pulse.npz'
    tests='--check'in sys.argv
    if tests:
        with np.load(filename,allow_pickle=False) as f:
            assert set(f.files)==set(arrays)
            for key,value in arrays.items():assert np.allclose(f[key],value,rtol=1.e-11,atol=1.e-12)
    else:np.savez_compressed(filename,**arrays)
    print('wet_spectrum_check.py',stats(data),stats(final),flush=True)
    trials=dict(ports=NAMES,records=data,inputs=hashes,raw_sha256=raw,count=2*len(raw),
       step_Hz=20,n=1000,full=stats(data),fine=stats(final),outline=sha(filename),
       original_rejections=len(ref['original_failures']),algorithm='Compare three settings and two inputs. Apply equal opposite isolated pulses with 2 µs edges, 12 µs flat. Form the odd waveform at each port. Isolate the external 1 µF capacitor at the quiet voltage. Restore the input exactly in the linear transfer. A short transform takes the first 60 percent of the record. A direct probe anchors the original circuit at 1 and 20 kHz. Compare open and shunted responses everywhere. Preserve the previous eight rejections. Linear extrapolation above 5 V is a sensitivity only.',
       hardware_verified=False,release=False)
    assert hashes=={p.name:sha(p)for p in paths}
    dest=E/'wet-pulse.json'
    if tests:assert read(dest)==trials
    else:dest.write_text(json.dumps(trials,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
