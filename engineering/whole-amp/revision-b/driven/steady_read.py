"""Measure the beginning and two terminal 5-cycle windows in the continuous switching solve."""
from pathlib import Path
import numpy as np
import sys,json
import pulse_trace as trace
from pulse_trace import fit,read,sha,HZ,h,hold,COUNT
from held_pwm import cm

E=Path(__file__).resolve().parent.parent/'evidence'
PREV=E/'fitted-switching.json'
CONDITIONS=((1,376),(2,424))


def moment(x,v,d,q,r):
    c=cm.currents(d,v)
    i,j=c['L1'],c['L2']
    supply=(i*v['srcp']+j*v['srcn'])/15.
    labels=['L1','L2','low','C17','C18','rail','dc']
    signals=[i,j,c['low'],c['C17'],c['C18'],supply,np.ones_like(x)]
    mat=np.array([[cm.product(x,p,t)for t in signals]for p in signals])
    assert np.linalg.eigvalsh(mat).min()>-1.e-10
    for n,k in enumerate(labels[:5]):
        assert abs(r['channels'][k]['rms_A']**2-mat[n,n])<1.e-10
    mean=r['watts']['output_W']/15.
    sample=15*(mat[6,5]-mean)
    assert abs(sample)<.0001
    a=q['copper']
    copper=a['actual_before_ohm']*(mat[0,0]+mat[1,1])+a['actual_pair_ohm']*mat[2,2]
    return dict(labels=labels,second=mat.tolist(),rail_mean_A=mean,
          energy_sampling_error_W=float(sample),board_series_W=float(copper))


def window(t,w,d,q,j):
    r=hold.evaluate(t,w,d,q,j)
    x,v=cm.section(t,w,(j-5)/HZ,j/HZ)
    current=moment(x,v,d,q,r)
    assert r['start_cycle']==j-4 and r['end_cycle']==j
    lo,hi=h.LIMITS
    margins=[min(u-lo,hi-u) for u in r['levels_Vpk']]
    assert abs(margins[-1]-r.pop('cycle18_margin_V'))<1.e-12
    r['last_margin_V']=margins[-1]
    r['minimum_margin_V']=min(margins)
    r['minimum_cycle']=j-4+int(np.argmin(margins))
    # This peak covers only the retained interval. The middle of the run is not retained.
    r['retained_peak_A']=r.pop('startup_to_end_abs_peak_A')
    return dict(reading=r,moments=current)


def pilot(work,ix,khz):
    key=fit.NAMES[ix]
    ref,=[r for r in read(PREV)['cases']if r['key']==key and r['khz']==khz]
    meta,d,_,_=fit.load(fit.address(work,key))
    for ns,kind in [(10,'pulse'),(5,'refined')]:
        src=fit.base(work,key,khz,ns).with_suffix('.npz')
        goal=ref[kind]
        assert sha(src)==goal['meta']['sha']
        with np.load(src,allow_pickle=False)as z:w={k:z[k] for k in z.files}
        t=w.pop('t')
        row=window(t,w,d,meta['request'],18)
        r=row['reading']
        assert r['levels_Vpk']==goal['reading']['levels_Vpk']
        assert r['channels']==goal['reading']['channels']
        assert r['capacitors']==goal['reading']['capacitors']
        assert r['watts']==goal['reading']['watts']
        np.testing.assert_allclose(row['moments']['second'],goal['moments']['second'],atol=1.e-12,rtol=0)
        assert abs(row['moments']['board_series_W']-goal['moments']['board_series_W'])<1.e-12
        print('steady_read.py pilot',ix,khz,ns,r['minimum_margin_V'],flush=True)


def compare(work,ix,khz,ns):
    job,_,(meta,d,mid,cmd)=trace.prepare(work,ix,khz,ns)
    key=fit.NAMES[ix]
    source=trace.rec(work,job)
    trace.verify(source,job)
    ref,=[r for r in read(PREV)['cases'] if r['key']==key and r['khz']==khz]
    avg=E/f'held-{key}-600-720.json'
    earlier=read(avg)
    assert earlier['fit']['transient']==meta['fixture'] and earlier['request']==meta['request']
    assert ref['request']==meta['request'] and not earlier['hardware_verified'] and not earlier['release']
    values={r['cycle']:r['peak_V']for r in earlier['results']['levels']}
    gain=2.*float(next(line for line in d.splitlines()if line.startswith('Bsrcp ')).split('7.5+(')[1].split(')*v(signal)')[0])
    times={}
    rows=[]
    with np.load(source.with_suffix('.npz'),allow_pickle=False)as z:
        for tag,ends in [('start',[18]),('end',[COUNT-5,COUNT])]:
            t=z[tag+'_t']
            w={k:z[tag+'_'+k]for k in (*h.NODES,'filter_draw')}
            active=(mid>=t[0])&(mid<=t[-1])
            active[0]=False
            err=gain*np.interp(mid[active],t,w['signal'])-cmd[active]
            assert np.max(abs(err))<.0015,np.max(abs(err))
            times[tag]=dict(first_s=float(t[0]),last_s=float(t[-1]),samples=len(t),
                        commands=int(sum(active)),max_command_difference_V=float(np.max(abs(err))))
            for j in ends:
                r=window(t,w,d,meta['request'],j)
                levels=r['reading']['levels_Vpk']
                r['matching_averaged_V']={str(i):values[i] for i in range(j-4,j+1)if i in values}
                r['minus_averaged_V']={str(i):levels[i-j+4]-values[i]for i in range(j-4,j+1)if i in values}
                if j==18:
                    r['short_max_difference_V']={str(k):float(np.max(np.abs(np.array(levels)-ref[n]['reading']['levels_Vpk'])))
                       for k,n in ((5,'refined'),(10,'pulse'))}
                rows.append(r)
    codes={p.name:sha(p) for p in (Path(__file__),Path(cm.__file__),Path(trace.__file__),PREV,avg)}
    return dict(key=key,khz=khz,ns=ns,reference=read(source),codes=codes,limits_V=h.LIMITS,windows=rows,
          time_ranges=times,observed_cycles=15,total_cycles=COUNT,samples_between_windows_retained=False,
          minimum_margin_V=min(r['reading']['minimum_margin_V']for r in rows),
          hardware_verified=False,operation_authorized=False,release=False)


if __name__=='__main__':
    assert __debug__
    work=Path(sys.argv[1])
    if '--pilot' in sys.argv:
        for ix,khz in CONDITIONS:pilot(work,ix,khz)
    else:
        ix,khz,ns=map(int,sys.argv[2].split(':'))
        assert (ix,khz) in CONDITIONS
        record=compare(work,ix,khz,ns)
        out=E/f'continuous-{fit.NAMES[ix]}-{khz}-{ns}.json'
        if '--check' not in sys.argv:out.write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')
        assert read(out)==json.loads(json.dumps(record,allow_nan=False))
        print('steady_read.py verified',out.name,record['minimum_margin_V'],flush=True)
