"""Bind the multiport and start-state trials. Keep all inconsistent and failed AC starts."""
from pathlib import Path
import sys
import json
import numpy as np
import wet_history as history
import wet_bias as bias
import wet_joined as joined
from wet_joined import E,ARCHES,LEVELS,host,read,sha
from wet_matrix import BINS,OUT as MATRIX
from mesh import dump

HERE=Path(__file__).resolve().parent
DEST=E/'wet-history.json'


def sequences(folder):
    seed=history.seed
    deps=[Path(x.__file__)for x in (history,history.w,seed,seed.cal,seed.cal.base)]+[E/'loss-wet.json',HERE/'wet_tone.py']
    signature={f.name:sha(f)for f in deps}
    data=[]
    for processor in ARCHES:
        for name,seq in history.SERIES.items():
            if processor=='x86_64'and name not in ('fresh','original'):continue
            p=folder/f'wet-history-{processor}-{name}.json'
            d=read(p)
            assert d['inputs']==signature
            assert d['arch']==processor and d['sequence']==name and not d['hardware_verified']and not d['release']
            assert [v['dc']for v in d['records']]==list(seq)
            a,b=d['records'][-2:]
            assert a==b
            data.append(dict(input=sha(p),prior=list(seq[:-2]),run=name,processor=processor,record=a))
    assert len(data)==6
    for row in data:
        r=row['record']
        for key in ('original','settings','decks'):assert r[key]==data[0]['record'][key]
    values={p:[q['record']['gain']for q in data if q['processor']==p]for p in ARCHES}
    assert all(len(set(t))==1 for t in values.values())
    gains={k:v[0]for k,v in values.items()}
    return dict(dependencies=signature,runs=data,gains=gains,range_V_V=max(gains.values())-min(gains.values()))


def starts(folder):
    path=folder/('wet-start-'+sha(Path(bias.__file__))[:8])
    deps=[Path(bias.__file__),HERE/'wet_tone.py',bias.SRC,Path(bias.seed.__file__),Path(bias.seed.cal.__file__)]
    signature={f.name:sha(f)for f in deps}
    success=[]
    fail=[]
    for f in sorted(path.glob('arm64-3.75-*-source-0.*')):
        if f.suffix=='.npz':
            with np.load(f,allow_pickle=False)as a:
                assert json.loads(str(a['inputs']))==signature
                q=json.loads(str(a['meta']))
                assert abs(abs(a['response'][0,49])-q['gain_1k'])<1.e-12
                assert q['target']==3.75 and not q['release']and not q['hardware_verified']
                success.append(dict(file=f.name,sha256=sha(f),**q))
        elif f.suffix=='.json':
            v=read(f)
            assert v['inputs']==signature and v['reason']=='no operating point' and not v['valid']
            fail.append(dict(job=v['job'],reason=v['reason'],sha256=sha(f)))
    assert len(success)==6 and len(fail)==6
    direct,=[q for q in success if q['method']=='direct']
    valid=[q for q in success if q['method']!='direct']
    assert abs(direct['bias']['balance_A'])>.0004 and max(abs(r['bias']['balance_A'])for r in valid)<1.e-10
    gain=[r['gain_1k'] for r in valid]
    return dict(inputs=signature,converged=success,rejected=fail,direct_error_A=direct['bias']['balance_A'],
                settled_range_V_V=max(gain)-min(gain))


def trials(folder):
    data=read(joined.OUT)
    q=read(MATRIX)
    assert q['matrix_hash']==sha(BINS)
    assert data['host']['cache_hash']==sha(folder/'wet-host.npz')
    assert len(data['rows'])==len(ARCHES)*len(LEVELS)*len(host.STATES)==56
    assert data['summary']['points']==len(data['rows'])*1000
    assert len(q['rows'])==14
    cases=[r for v in q['rows'] for r in v['raw']]
    checks=read(E/'wet-tail.json')
    assert all(sha(folder/r['file'])==r['sha256']for r in cases)
    assert sum(len(r['decks'])for r in cases)==84
    assert all(sha(folder/r['path'])==r['sha256']for r in checks['raw'])
    assert sum(len(r['decks'])for r in checks['raw'])==checks['base_count']==24
    assert len(checks['records'])==8 and all(r['shunt_within']for r in checks['records'])
    rows=checks['records']
    times=rows[0]['tail_difference_V'].keys()
    tail={k:dict(all_V=max(r['tail_difference_V'][k]['maximum']['value']for r in rows),
                 out_V=max(r['tail_difference_V'][k]['out']['value']for r in rows))for k in times}
    assert all(not r['all_decrease']and r['last_change']>0 for r in data['monotonicity'])
    return dict(control_checks=tail,max_shunt_V=max(r['shunt_V']['value']for r in rows),
      two_port_shunt_V_V=max(r['shunt_V']for r in q['rows']),pulse_pairs=len(cases),
      normalized_V=checks['scale_V'],hosts=18,frequencies=q['bins'],independent_bins=data['summary']['points'])


def run(folder,check):
    source=[Path(__file__),E/'wet-tail.json',E/'wet-settled.json',E/'wet-pulse.json',joined.OUT,MATRIX,BINS,
           Path(joined.__file__),Path(host.__file__),HERE/'wet_matrix.py',HERE/'wet_tail.py']
    stamp={f.name:sha(f)for f in source}
    evidence=dict(inputs=stamp,history=sequences(folder),starts=starts(folder),trial=trials(folder),
        method='Use the same deck and commands in the two repeated 3.75 V calculations. Inspect both processor builds. Keep settled pulse data, AC results, invalid starts and rejected commands separate.',
        release=False,hardware_verified=False)
    assert stamp=={f.name:sha(f)for f in source}
    if check:assert read(DEST)==evidence
    else:dump(DEST,evidence)
    print('wet_review.py',evidence['history']['gains'],evidence['trial'],flush=True)


if __name__=='__main__':run(Path(sys.argv[1]),'--check'in sys.argv)
