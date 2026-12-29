"""Replay the signed warm circuits and save mean current products over the last 100 ms."""
from pathlib import Path
from hashlib import sha256
import json,sys,time
import numpy as np
HERE=Path(__file__).resolve().parent
L=HERE.parent
sys.path.insert(0,str(L/'heat'))
import profiles
from profiles import w,read,sha
HOLD=dict(release=False,hardware_verified=False,operation_authorized=False)


def circuit(folder,name):
    path=w.E/('loss-'+name+'.json')
    row=read(path)
    assert not row['hardware_verified'] and not row['release']
    line=row['line_V']
    if float(line).is_integer():line=int(line)
    n=row['steps']
    profile=row.get('profile','reference')
    if profile=='reference':
        deck,meta=w.circuit(folder,line,n)
    else:
        deck,meta=profiles.make(folder,line,n,profile)
    assert all(row[k]==v for k,v in meta.items())
    assert row['reader_hash']==sha(Path(w.__file__))
    parts=dict(w.cards(deck))
    names=w.probes(parts)
    if profile!='reference':names=sorted(set(names+['v(power_a)','v(power_b)','v(z_ma)']))
    x=row['windows'][-1]
    assert set(parts)==set(x['cards']) and x['span_s']==.1
    stamps=dict(archive=sha(path),file=path.name,fixture=row['fixture'],steps=n,profile=profile,line_V=line,
        code=sha(Path(__file__)),runtime=sha(Path(w.SP.__file__)),reader=row['reader_hash'],
        profiles=sha(Path(profiles.__file__)),names=sha256(json.dumps(names).encode()).hexdigest(),
        cards=list(parts),end_s=x['end_s'],span_s=x['span_s'],**HOLD)
    return deck,parts,names,x,stamps


def products(t,v,parts,end,span):
    x=np.r_[end-span,t[(t>end-span)&(t<end)],end]
    assert t[0]<=x[0] and x[-1]<=t[-1]+1.e-12
    dt=np.diff(x)
    wt=.5*np.r_[dt[0],dt[:-1]+dt[1:],dt[-1]]/span
    assert min(wt)>0 and abs(wt.sum()-1)<1.e-10
    # Positive current enters node one. The full cross product includes the DC term.
    data=np.empty((len(parts),len(x)))
    v['v(0)']=np.zeros_like(t)
    for j,(k,(a,b,val)) in enumerate(parts.items()):
        if k[0].upper()=='R':raw=(v['v('+a+')']-v['v('+b+')'])/w.number(val)
        else:raw=v['@'+k.lower()+('[id]'if k[0].upper()=='D'else'[i]')]
        data[j]=np.interp(x,t,raw)
    output=np.interp(x,t,v['v(speaker)'])
    fund=abs(2*np.sum(wt*output*np.exp(-2j*np.pi*1000*x)))**2/16
    avg=data@wt
    data*=np.sqrt(wt)
    gram=data@data.T
    return gram,avg,len(x),float(fund)


def compare(gram,avg,n,fund,prev,keys):
    assert gram.shape==(len(keys),len(keys))and len(avg)==len(keys)
    assert np.isfinite(gram).all() and np.isfinite(avg).all()
    assert np.max(abs(gram-gram.T))<1.e-10
    assert np.min(np.linalg.eigvalsh(gram-np.outer(avg,avg)))>-1.e-9
    rng=np.sqrt(gram.diagonal())
    row=prev['cards']
    before=np.array([row[k]['rms_A']for k in keys])
    orig=np.array([row[k]['mean_A']for k in keys])
    diff=abs(rng-before)
    mean=abs(avg-orig)
    worst=int(diff.argmax())
    errors=dict(samples=n,prior_samples=prev['samples'],output_W=fund,
        drift_W=float(abs(fund-prev['fundamental_W'])),peak_rms_A=float(max(diff)),
        peak_mean_A=float(max(mean)),part=keys[worst],peak_reference_A=float(before[worst]))
    return errors


def run(folder,name,verify):
    deck,parts,names,prev,stamps=circuit(folder,name)
    out=folder/'board/terminal'
    out.mkdir(parents=True,exist_ok=True)
    record=out/(name+'.json')
    archive=record.with_suffix('.npz')
    if not verify and not record.exists():
        print('moments.py replay',name,stamps['fixture'][:12],len(parts),len(names),flush=True)
        t,v=w.simulate(deck,names,prev['end_s'],stamps['steps'])
        gram,avg,n,fund=products(t,v,parts,stamps['end_s'],stamps['span_s'])
        del t,v
        errors=compare(gram,avg,n,fund,prev,list(parts))
        print('moments.py replay check',name,errors,flush=True)
        np.savez_compressed(archive,gram=gram,avg=avg)
        obj=dict(**stamps,moments_hash=sha(archive),errors=errors)
        part=record.with_suffix('.part')
        part.write_text(json.dumps(obj,allow_nan=False,sort_keys=True)+'\n')
        part.replace(record)
    obj=read(record)
    assert all(obj[k]==v for k,v in stamps.items())and obj['moments_hash']==sha(archive)
    with np.load(archive,allow_pickle=False)as f:
        e=obj['errors']
        assert compare(f['gram'],f['avg'],e['samples'],e['output_W'],prev,stamps['cards'])==e
    assert e['peak_rms_A']<1.e-7 and e['peak_mean_A']<1.e-7 and e['drift_W']<1.e-5,e
    print('moments.py verified',name,round(time.perf_counter()-start,2),e['samples'],e['peak_rms_A'],flush=True)


if __name__=='__main__':
    assert __debug__
    start=time.perf_counter()
    run(Path(sys.argv[1]),sys.argv[2],'--check'in sys.argv)
