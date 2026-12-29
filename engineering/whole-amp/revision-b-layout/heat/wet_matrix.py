"""Resolve the four linear wet-cell transfers from independent opposite pulses."""
from pathlib import Path
import json
import sys
import numpy as np
import wet_host as host
import wet_pulse as probe
import wet_spectrum as spec
from wet_host import ARCHES,E,F,read,sha

RAW=E/'wet-pulse.json'
ARCHIVE=E/'wet-pulse.npz'
BIAS=E/'loss-wet.json'
OUT=E/'wet-matrix.json'
BINS=E/'wet-matrix.npz'
LEVELS=(0.,.005,1.25,2.5,3.75,4.995,5.)
PATHS=((False,'source'),(False,'test'),(True,'source'))


def tag(arch,level):
    return f'{arch}_{level:g}_fine'


def spectrum(folder,arch,q,short,port,cut,old):
    level=q['command_V']
    x,meta=spec.spectra(folder,arch,level,'fine',short,port,cut)
    deps=[Path(probe.__file__),BIAS,Path(probe.__file__).with_name('wet_tone.py')]
    assert meta['input_sha256']=={p.name:sha(p)for p in deps}
    assert meta['dt']==probe.CASES['fine'][0] and q['trim_total_ohm']==read(host.REF)['matched_feedback_ohm']
    d=probe.prepared(q,short)
    assert 'Itest 0 out' in d and 'Vport in 0' in d and 'CIN in acin' not in d
    from hashlib import sha256
    decks=[sha256(probe.pulse(d,port,sgn*probe.MODES[port][1]).encode()).hexdigest() for sgn in (1,-1)]
    assert decks==meta['decks']
    name=meta['file']
    signature=sha(folder/name)
    if level>=3.75:assert old['raw_sha256'][name]==signature
    return x,dict(file=name,sha256=signature,decks=decks,bias=meta['bias'])


def ports(folder,arch,q,cut,old,archive):
    level=q['command_V']
    terms=[spectrum(folder,arch,q,short,port,cut,old) for short,port in PATHS]
    a,b,c=[x[0] for x in terms]
    # Current into the amplifier input is the negative of the cell input load.
    # The second column has an independent current source into the output.
    y=spec.Y
    def combine(u,v):
        m=np.zeros((len(y),2,2),complex)
        m[:,0,0]=-y*u[4]/(y+u[4])
        m[:,0,1]=-y*v[4]/(y+u[4])
        m[:,1,0]=spec.restore(u,None)[0]
        m[:,1,1]=spec.restore(u,v)[0]
        return m
    m=combine(a,b)
    if level>=3.75 and cut==1.:
        for (closed,port),val in zip(PATHS,[spec.restore(a,None),spec.restore(a,b),spec.restore(c,None)]):
            key=tag(arch,level)+'_'+port+'_'+str(int(closed))
            assert np.max(abs(archive[key]-val))<1.e-11
    predicted=m[:,:,0]-m[:,:,1]*(spec.EXTRA*m[:,1,0]/(1+spec.EXTRA*m[:,1,1]))[:,None]
    measured=combine(c,b)[:,:,0]
    residual=np.max(abs(predicted-measured),axis=0)
    assert np.isfinite(m).all() and min(abs(1+spec.EXTRA*m[:,1,1]))>.5
    assert max(abs(m[:,0,0]))<1.1e-5
    return m,dict(raw=[r[1]for r in terms],shunt_A=float(residual[0]),shunt_V=float(residual[1]),
                  gain_1k=float(abs(m[F.K,1,0])),Zout_1k_ohm=float(abs(m[F.K,1,1])))


def solve(folder,arch,q,old,archive):
    m,s=ports(folder,arch,q,1.,old,archive)
    short,_=ports(folder,arch,q,.6,old,archive)
    errors=np.max(abs(m-short),axis=0)
    s.update(arch=arch,command_V=q['command_V'],shortened_max_error=errors.tolist())
    print('wet_matrix.py',arch,q['command_V'],s['gain_1k'],s['shunt_A'],s['shunt_V'],flush=True)
    return m,s


def run(folder,verify):
    old=read(RAW)
    assert not old['hardware_verified'] and not old['release']
    items=read(BIAS)['rows']
    assert tuple(v['command_V'] for v in items)==LEVELS
    files=[Path(__file__),Path(spec.__file__),Path(probe.__file__),Path(host.__file__),Path(host.seed.__file__),
           Path(probe.__file__).with_name('wet_tone.py'),RAW,BIAS,ARCHIVE,host.REF]
    hashes={p.name:sha(p)for p in files}
    assert all(hashes[k]==old['inputs'][k]for k in ['wet_pulse.py','wet_tone.py','wet_spectrum.py','loss-wet.json'])
    rows=[]
    matrices={}
    with np.load(ARCHIVE,allow_pickle=False)as archive:
        for q in items:
            pair=[solve(folder,a,q,old,archive)for a in ARCHES]
            assert [r['decks']for r in pair[0][1]['raw']]==[r['decks']for r in pair[1][1]['raw']]
            for value,row in pair:
                matrices[tag(row['arch'],row['command_V'])]=value
                rows.append(row)
    assert hashes=={p.name:sha(p)for p in files}
    assert len(matrices)==len(rows)==14
    if not verify:np.savez_compressed(BINS,**matrices)
    with np.load(BINS,allow_pickle=False)as z:
        assert set(z.files)==set(matrices) and all(np.array_equal(z[k],v)for k,v in matrices.items())
    result=dict(rows=rows,inputs=hashes,matrix_hash=sha(BINS),bins=len(spec.FREQ),min_Hz=20,max_Hz=20000,step_Hz=20,
       method='Use only the source and test columns of each settled probe. Restore the 1 uF input mathematically. Measure the second output load with a direct paired probe. Report its residual per volt of audio input. Each entry is a complex small-signal transfer. No frequency response of a moving contact or tank.',
       hardware_verified=False,release=False)
    if verify:assert read(OUT)==result
    else:OUT.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]),'--check'in sys.argv)
