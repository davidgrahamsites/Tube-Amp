"""Compare 20 kHz averaged and BD switching drives. Include a paired capacitor current for each leg."""
from pathlib import Path
import json,sys
import numpy as np
import aligned
import currents as cm
from aligned import full,source,sha,read

E=source.h.E
OUT=E/'driven.json'
LIMITS=source.h.LIMITS
REFINE=(('choke:1',376),('choke:2',424),('cross:3',376),('cross:4',424))


def measure(folder,key,m,d,khz,ns,unmodified=False):
    path=(full if unmodified else aligned).base(folder,key,khz,ns)
    doc=read(path.with_suffix('.json'))
    record=path.with_suffix('.npz')
    assert doc['sha']==sha(record) and doc['source_trace']==m['trace']
    assert doc['code']==(full if unmodified else aligned).CODE
    assert doc['key']==key and doc['ns']==ns and doc['khz']==khz
    assert not doc['hardware_verified'] and not doc['release']and doc['cycles']==18
    assert doc['edge_ns']==4 and doc['area_error_V']<1.e-8
    with np.load(record,allow_pickle=False)as f:
        w={tag:f[tag]for tag in f.files}
    t=w.pop('t')
    assert t[0]==0 and abs(t[-1]-.0009)<1.e-10 and np.all(np.diff(t)>0)and max(np.diff(t))<1.0001e-9*ns
    result=cm.window(t,w,m['request'],d)
    assert result['worst_cycle_balance_W']<.00015
    assert max(abs(q['difference_C'])for q in result['capacitors'].values())<.10e-9
    assert min(w['srcp'])>=-1.e-8 and max(w['srcp'])<=15.+1.e-8
    assert min(w['srcn'])>=-1.e-8 and max(w['srcn'])<=15.+1.e-8
    assert abs(result['levels_Vpk'][-1]-source.h.rm.trial.levels(t,w['fx_return'],20000)['fundamental_Vpk'])<.0001
    return dict(meta=doc,reading=result)


def compare(a,b):
    return dict(rms_delta_A={k:r['rms_A']-a['channels'][k]['rms_A']for k,r in b['channels'].items()},
        level_delta_V=b['level_Vpk']-a['level_Vpk'],
        cycles_delta_V=[v-u for u,v in zip(a['levels_Vpk'],b['levels_Vpk'],strict=True)],
        delta_power_W={k:b['watts'][k]-a['watts'][k]for k in a['watts']},
        delta_loss_W={k:b['losses_W'][k]-a['losses_W'][k]for k in a['losses_W']})


def review(folder,partial):
    rows=[]
    inputs={}
    fine=[]
    first={}
    for key in source.KEYS:
        m,d,t,w=source.load(source.base(folder,key))
        q=m['request']
        ref=cm.window(t,w,q,d)
        assert abs(ref['levels_Vpk'][-1]-m['level']['fundamental_Vpk'])<.00001
        assert ref['worst_cycle_balance_W']<1.e-5
        inputs[key]=dict(trace=m['trace'],fixture=m['fixture'],request=q,reading=ref)
        for f in full.CARRIERS:
            if partial and not aligned.base(folder,key,f,10).with_suffix('.json').exists():continue
            data=measure(folder,key,m,d,f,10)
            r=data['reading']
            delta=compare(ref,r)
            # Positive means that a switched leg has room at the specified voltage boundary.
            margin=min(min(v-LIMITS[0],LIMITS[1]-v)for v in r['levels_Vpk'])
            point=.5e-3/f
            first_volts=float(np.interp(point,t,w['srcp']-w['srcn']))
            assert abs(first_volts)<.001
            rows.append(dict(key=key,khz=f,pwm=data,first_command_replaced_V=first_volts,
                worst_cycle_margin_V=margin,against_averaged=delta))
            if key=='choke:2' and f==400:
                raw=measure(folder,key,m,d,f,10,True)
                first=dict(raw=raw,aligned_minus_raw=compare(raw['reading'],r))
                assert abs(first['aligned_minus_raw']['level_delta_V'])<.001
            if (key,f)in REFINE:
                if partial and not aligned.base(folder,key,f,5).with_suffix('.json').exists():continue
                revised=measure(folder,key,m,d,f,5)
                difference=compare(r,revised['reading'])
                fine.append(dict(key=key,khz=f,pwm=revised,against_10ns=difference))
    assert len(rows)>0
    if not partial:assert len(rows)==12 and len(fine)==4 and first
    def high(ref,kind):
        def read(row):return row['pwm']['reading']['channels'][ref][kind]
        pick=max(rows,key=read)
        return dict(key=pick['key'],khz=pick['khz'],A=read(pick))
    record=dict(inputs=inputs,limits_V=LIMITS,rows=rows,first=first,refinement=fine,
        passes_in_5_cycles=sum(1 for x in rows if x['worst_cycle_margin_V']>=0),
        maxima={n:{k:high(n,k) for k in ['rms_A','abs_peak_A']}for n in ref['channels']},
        method={p.name:sha(p)for p in [Path(cm.__file__),Path(__file__)]},
        window=[cm.FIRST,cm.FINAL],release=False,hardware_verified=False)
    return record


if __name__=='__main__':
    partial='--pilot'in sys.argv
    r=review(Path(sys.argv[1]),partial)
    if not partial:
        if '--check'in sys.argv:assert read(OUT)==r
        else:OUT.write_text(json.dumps(r,indent=1,allow_nan=False)+'\n')
    print('review_pwm.py',r['passes_in_5_cycles'],'of',len(r['rows']),'pass',len(r['refinement']),'refined')
    print('first',r['first']['aligned_minus_raw']['level_delta_V'])
    for row in r['rows']:print(row['key'],row['khz'],round(row['worst_cycle_margin_V'],6),round(row['pwm']['reading']['level_Vpk'],5))
    for row in r['refinement']:print('step',row['key'],row['khz'],row['against_10ns']['level_delta_V'])
