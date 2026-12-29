"""Contrast pickup power and winding reserve. Retain the original rating tests."""
from pathlib import Path
import sys
import json
import account as a
from account import ph,o

def line132(reduced):
    assert reduced['label']=='reduced'
    y=reduced['options']['CB349']
    base=reduced['reference']['pre']
    p1=base['fundamental_W']
    p0=reduced['speaker']['pre_W']
    i1=reduced['comparison']['CB349']['old_copy_A'][0]
    i0=y['openings_A'][0]
    assert base['steps']==reduced['circuit']['base']['steps']==256
    assert p0<24.975<p1 and i0<o.OPEN<i1
    slope=(i1-i0)/(p1-p0)
    needed=(i1-o.OPEN)/(p1-24.975)
    at=p1-(i1-o.OPEN)/slope
    lower=reduced['circuit']['fraction']
    fraction=lower+(1-lower)*(o.OPEN-i0)/(i1-i0)
    assert abs(p0+(fraction-lower)/(1-lower)*(p1-p0)-at)<1.e-10
    return dict(original_W=p1,reduced_W=p0,loss_W=p1-p0,original_A=i1,reduced_A=i0,
         slope_A_W=slope,needed_A_W=needed,ratio=needed/slope,secant_W=at,
         secant_fraction=fraction,steady_rating=False,
         scope='Compare two pre-event windows only. Linear interpolation cannot rule out unknown curvature.')

def loss(trial):
    d=trial['circuit']
    average={key:sum(x['W']for x in values[1:])/(len(values)-1)for key,values in d['windings'].items()}
    total=sum(average.values())
    assert abs(total-trial['speaker']['repeated_HV_W'])<1.e-10
    assert abs(total*3*d['period_ms']/1000-trial['speaker']['three_period_J'])<1.e-10
    return dict(winding_W=average,total_W=total,pre_W=trial['speaker']['pre_HV_W'],
                peak_window_W=trial['speaker']['peak_HV_W'],source_error_A=d['current_error_A'])

def crossings(control):
    assert control['label']=='control'
    row=control['options']['CB349']
    direct=control['options']['RESI_trim']
    copy=control['comparison']['RESI_trim']['old_copy_A']
    start=control['circuit']['schedule_s']
    times=[start[0]+(q['first_slow_sample']+.5*q['phase'])/o.RATE
        for q in row['histories']if q['first_slow_sample']is not None]
    assert start[2]+.10004<min(times)<control['circuit']['end_s']
    assert direct['first_limit']==3 and row['first_limit']==2
    assert direct['direct_flags']==['open_A'] and set(row['direct_flags'])=={'open_A','slow_A'}
    assert all(abs(diff)<1.e-10 for c in control['comparison'].values()for diff in c['direct_minus_copy_A'][:2])
    return dict(actual_third_A=direct['openings_A'][2],copy_third_A=copy[2],
        third_difference_A=direct['openings_A'][2]-copy[2],slow_crossing_s=min(times),
        elapsed_from_normal_s=min(times)-start[2]-.10004)

def summary(root):
    docs={}
    used=[Path(__file__)]
    for k in a.LABELS:
        f=a.STORE/f'{k}.json'
        d=ph.read(f)
        assert a.verify(root,d,k)
        docs[k]=d
        used.append(f)
    original=docs['control']['circuit']
    pilot=docs['limited']['circuit']
    assert original['base']==pilot['base'] and original['schedule_s']==pilot['schedule_s']
    def times(d):
        return list(map(float,d['command'].split('PWL(')[1][:-1].split()[0::2]))
    assert times(original)==times(pilot) and pilot['stop_s']==original['end_s']==.3+3*800/1000
    out=dict(**a.FALSE,inputs={p.name:ph.sha(p)for p in used},events=9,
       accepted=sum(z['circuit']['accepted']for z in docs.values()),
       fits=line132(docs['reduced']),earlier=crossings(docs['control']),
       heat={k:loss(docs[k])for k in ('limited','reduced')},
       clip_W={k:z['speaker']['command_W']for k,z in docs.items()},
       direct_failures={k:[key for key,v in z['options'].items()if v['direct_flags']]for k,z in docs.items()},
       copy_failures={k:[key for key,v in z['options'].items()if v['replay_flags']]for k,z in docs.items()})
    return out

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    value=summary(Path(sys.argv[1]))
    dest=a.STORE/'comparison.json'
    if '--check'in sys.argv:assert ph.read(dest)==value
    else:dest.write_text(json.dumps(value,allow_nan=False,indent=1)+'\n')
    print('performance.py',value['accepted'],value['direct_failures'],value['copy_failures'])
