"""Read a completed T05 switched trace. No call to a circuit solver is made."""
import importlib,json,sys
from pathlib import Path
from hashlib import sha256
import numpy as np
import margins
HERE=Path(__file__).resolve().parent
D=HERE.parent
HOLD=dict(release=False,operation_authorized=False,hardware_verified=False)
def sha(p):return sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())


def source(work,letter,member):
    assert letter in ('e','f')and member in (1,2)
    folder=D/('revision-'+letter)/'analysis'
    sys.path.insert(0,str(folder))
    driver=importlib.import_module('continuous_'+letter)
    reader=importlib.import_module('steady_read')
    khz=(376,424)[member-1]
    ns=8 if letter=='e' and member==2 else 5
    args=('half-all',member,khz,ns)
    addr,label,_=driver.select(work,*args[:2])
    meta,deck,_,_=driver.load(addr)
    tag=f'drive-half-all-{member}-'
    short=folder/'evidence'/(tag+('refined' if member==1 else 'pulse')+'.json')
    hold=folder/'evidence'/(tag+'hold.json')
    a,b=read(short),read(hold)
    for r in a,b:
        assert all(r[k]==v for k,v in HOLD.items())
        assert r['board']==meta['pcb']['strategy']=='T05-'+letter.upper()
        assert r['fit']['transient']==meta['fixture'] and r['member']==member
        assert r['signal_hz']==20000 and r['model']==meta['pcb']['model']
        assert r['setting']=='half-all'and r['fit']['trim_ohm']==meta['fit']['trim_ohm']
    assert a['data']['khz']==khz and a['data']['edge_ns']==4.
    assert b['data']['checked_cycles']==703
    assert a['data']['limits_Vpk']==list(reader.h.LIMITS)
    code=[Path(__file__),Path(margins.__file__),Path(reader.__file__),Path(reader.cm.__file__),
          Path(driver.__file__),Path(driver.levels.__file__),Path(driver.trace.__file__),
          Path(reader.hold.__file__),folder.parent/'board/T05_Return.kicad_pcb',short,hold]
    info=dict(source={str(p.relative_to(D.parent)):sha(p)for p in code},case=meta['pcb']['strategy'],
         carrier_kHz=khz,role=a['model'],step_ns=ns,short_step_ns=a['step_ns'],
         trim_ohm=a['fit']['trim_ohm'],pcb=meta['pcb'],fixture=meta['fixture'],
         low_series_ohm=reader.cm.scalar(deck,'Rlowcopper'),
         high_ohm=reader.cm.scalar(deck,'Rhighcopper'),**HOLD)
    return driver,reader,addr,label,args,meta,deck,a['data'],b['data'],info


def compare_short(reader,addr,label,meta,deck,ref):
    f=addr.with_name(f"pwm-{label}-{ref['khz']}-{ref['step_ns']}.json")
    rec=read(f)
    pack=f.with_suffix('.npz')
    assert sha(pack)==rec['sha']==ref['trace']
    assert rec['source_trace']==meta['trace'] and rec['cycles']==18
    with np.load(pack,allow_pickle=False)as z:
        w={k:z[k]for k in z.files}
    t=w.pop('t')
    early=reader.window(t,w,deck,meta['request'],18)
    values=early['reading']['levels_Vpk']
    wanted=ref['switching']
    np.testing.assert_allclose(values,wanted['levels_Vpk'],rtol=0.,atol=1.e-10)
    assert abs(early['reading']['minimum_margin_V']-wanted['worst_V'])<1.e-10
    print('compare.py short reference',label,ref['step_ns'],len(t),wanted['worst_V'],flush=True)
    return values


def load_windows(reader,pack,meta,deck,mid,cmd):
    gain=2.*float(next(s for s in deck.splitlines()if s.startswith('Bsrcp ')).split('7.5+(')[1].split(')*v(signal)')[0])
    result=[]
    ranges={}
    with np.load(pack,allow_pickle=False)as fields:
        for tag,ends in [('start',[18]),('end',[715,720])]:
            t=fields[tag+'_t']
            w={k:fields[tag+'_'+k]for k in (*reader.h.NODES,'filter_draw')}
            active=(mid>=t[0])&(mid<=t[-1])
            active[0]=False
            error=gain*np.interp(mid[active],t,w['signal'])-cmd[active]
            peak=float(np.max(abs(error)))
            assert peak<.0015,peak
            ranges[tag]=dict(first_s=float(t[0]),last_s=float(t[-1]),points=len(t),
                  command_count=int(sum(active)),command_error_V=peak)
            for j in ends:
                r=reader.window(t,w,deck,meta['request'],j)
                result.append(r)
    return result,ranges


def compare(work,letter,member,short_only,check):
    driver,reader,addr,label,args,meta,deck,pulse,average,info=source(work,letter,member)
    short=compare_short(reader,addr,label,meta,deck,pulse)
    if short_only:return
    job,_,path,(data,d,mid,cmd)=driver.prepare(work,*args)
    assert data==meta and d==deck
    assert job['cycles']==margins.COUNT and job['carrier']==args[2]and job['ns']==args[3]
    assert job['pulses']==round(args[2]*1000*margins.COUNT/margins.HZ)
    driver.trace.verify(path,job)
    rows=driver.levels.verify(path)
    windows,regions=load_windows(reader,path.with_suffix('.npz'),meta,deck,mid,cmd)
    comp=margins.compare_summary(rows,windows,reader.h.LIMITS,args[2],average['levels'],short)
    control=read(path)
    assert all(job[k]==v for k,v in HOLD.items())
    item=dict(**info,trace=sha(path),trace_data=control['trace'],samples=control['samples'],
        time_s=control['duration_s'],max_step_s=control['largest_s'],pulses=job['pulses'],
        fixture_switched=job['fixture'],area_error_V=job['area_error_V'],
        levels_sha=sha(driver.levels.values(path)),windows=windows,intervals=regions,
        periods_Vpk=[r['value_Vpk']for r in rows],summary=comp,measured_on_bench=False)
    out=HERE/'evidence'/f'{letter}-{args[2]}.json'
    raw=json.dumps(item,allow_nan=False,sort_keys=True,separators=(',',':'))+'\n'
    if not check:out.write_text(raw)
    assert out.read_text()==raw
    print('compare.py',letter,member,comp['by_cycle']['after_start'],comp['largest_tail_step_V'])


if __name__=='__main__':
    assert __debug__
    compare(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3]),'--short'in sys.argv,'--check'in sys.argv)
