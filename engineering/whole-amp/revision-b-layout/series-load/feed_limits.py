"""Calculate the extra regulated current once for each proposed J2 input and each right channel state."""
from pathlib import Path
import csv,math,sys,hashlib,json
HERE=Path(__file__).resolve().parent
L=HERE.parent
R=L.parent/'revision-b'
E=HERE/'evidence'
BASE=R/'evidence/bridge-budget.json'
FEED=R/'return-safing/evidence/feed.csv'
CHAIN=FEED.with_name('feed-series.csv')
read=lambda f:json.loads(f.read_bytes())
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
HOLD=dict(hardware_verified=False,release=False,operation_authorized=False)


def rows(path):
    with path.open() as src:data=list(csv.DictReader(src))
    a={row['key']:row for row in data}
    assert len(a)==len(data)==576
    return a


def demand():
    allowance=1000*read(BASE)['available_A']
    assert abs(allowance-59.600421157)<1.e-8
    prior,series=map(rows,(FEED,CHAIN))
    assert prior.keys()==series.keys()
    maxima={}
    for kind in ('parallel','reference','reduced','local'):
        for volts in (145,150,154):
            for drop in (0,9):
                for state in ('off','on'):
                    key=f'J2_{volts}_drop_{drop}_{state}_mA'
                    group,field=(prior,key) if kind=='parallel' else (series,kind+'_'+key)
                    value={k:float(q[field]) for k,q in group.items()}
                    high=max(value.values())
                    assert all(0<x<180 for x in value.values())
                    cases=sorted(k for k,v in value.items() if abs(v-high)<1.e-9)
                    maxima[kind+'_'+key]=dict(current_mA=high,delta_mA=high-allowance,
                        round_up_mA=math.ceil(high-allowance),count=len(value),keys=cases,
                        J2_V=volts/10,D1_V=drop/10,VP_V=(volts-drop)/10,right=state,
                        stresses=sorted(set(prior[k]['stress'] for k in cases)))
    bounds={f'{k}_{s}':max(v['round_up_mA'] for name,v in maxima.items()
          if name.startswith(k+'_') and v['right']==s)
          for k in ('parallel','reference','reduced','local') for s in ('off','on')}
    return dict(allowance_mA=allowance,maxima=maxima,bounds_mA=bounds,**HOLD,
        inputs={str(f.relative_to(R.parent)):sha(f)for f in (BASE,FEED,CHAIN,Path(__file__))})


if __name__=='__main__':
    assert __debug__
    output=demand()
    file=E/'demands.json'
    if '--check'in sys.argv:assert read(file)==output
    else:file.write_text(json.dumps(output,sort_keys=True,indent=1,allow_nan=False)+'\n')
    print('feed_limits.py',output['bounds_mA'])
