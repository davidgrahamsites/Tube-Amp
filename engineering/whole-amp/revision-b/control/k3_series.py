"""Compare a series TVS pair against the unchanged one-device K3 fixture."""
from hashlib import sha256
from pathlib import Path
import json
import sys
from itertools import product
from k3_high import corner, STUDY, k, simulate

E=k.REV/'evidence'
PART='SMBJ18A'
LOW,HIGH=STUDY[PART]
VCEO=160.
TEST_V=13.2
TARGET=.025


def options():
    # Use a lumped 0.2 ohm pulse slope for the conducting stack as in the original.
    for path in (*k.DAMPNET,'D341 short','D342 short'):
        yield 'pair',path,2*LOW,2*HIGH
    for path in ('both','both open','D341 open','D342 open'):
        yield 'mixed',path,LOW+HIGH,LOW+HIGH
    # The two one-short states are identical in this series model.
    for path in ('both','D341 open','D342 open','both open'):
        yield 'one short',path,LOW,HIGH


def specs(ref):
    for (name,path,low,high),lead,variant in product(options(),(1,10,100),('slow','voltage')):
        yield dict(case=ref,rail_V=TEST_V,path=path,uH=lead,variant=variant,lower_V=low,
                   upper_V=high,charge_nC=200,stack=name)


def limits(sets):
    cases=[q for q in sets if q['settled_trial_s'] is not None]
    return dict(count=len(sets),held=len(sets)-len(cases),
        late=sum(q['settled_trial_s']>TARGET for q in cases),
        min_V=min(q['collector_min_V'] for q in sets),
        max_V=max(q['collector_peak_V'] for q in sets),
        peak_driver_A=max(q['switch_peak_A'] for q in sets),
        max_s=max((q['settled_trial_s'] for q in cases),default=None),
        max_resistor_W=max(q[b]['peak_per_resistor_W'] for b in ('local','remote') for q in sets),
        max_resistor_J=max(q[b]['per_resistor_J'] for b in ('local','remote') for q in sets),
        max_TVS_stack_A=max(q['TVS_peak_A'] for q in sets),
        max_TVS_stack_J=max(q['TVS_event_J'] for q in sets),
        max_Q2_J=max(q['switch_event_J'] for q in sets))


def extremes(rows):
    pick=[]
    for f in ('settled_trial_s','collector_peak_V','TVS_event_J','TVS_peak_A','switch_event_J',
              'local','remote'):
        for mode in ('one short','pair'):
            def value(q):
                return q[f]['peak_per_resistor_W'] if f in ('local','remote') else q[f]
            q=max((q for q in rows if q['scope']['stack']==mode),key=value)
            if q['index'] not in pick:pick.append(q['index'])
    return pick


def build():
    old=json.loads((E/'k3-high.json').read_text())
    select=old['selection']
    assert select['name']==PART and select['low']==LOW and select['high']==HIGH
    ref=select['worst']['row']
    assert select['worst']['rail_V']==TEST_V
    bounds={}
    for knee in [LOW,2*LOW,LOW+HIGH]:
        trial=corner(TEST_V,knee)
        bounds[str(knee)]=dict(size=len(trial),longest=max(trial,key=lambda r:r['settled_s']),
                               late=sum(q['margin_s']<0 for q in trial))
    raw=[]
    for n,spec in enumerate(specs(ref)):
        raw.append(simulate((n,spec)))
        if n%10==0:print('k3_series.py',n,spec['stack'],spec['path'],flush=True)
    hold=[q for q in old['samples'] if q['held_due_to_fault']]
    survivor=[q for q in raw if q['scope']['stack']=='one short' and q['scope']['path']=='both']
    key=lambda q:(q['scope']['uH'],q['scope']['variant'])
    assert len(hold)==len(survivor)==6 and {key(q) for q in hold}=={key(q) for q in survivor}
    assert all(q['scope']['path']=='TVS short' for q in hold)
    # Exact decks after loss of one suppressor must match the original intact circuit.
    intact={key(q):q for q in old['samples'] if q['scope']['path']=='both'}
    assert all(intact[key(q)]['deck_sha256']==q['deck_sha256'] for q in survivor)
    checks=[]
    for i in extremes(raw):
        q=raw[i]
        z=simulate((i,dict(q['scope'],step=.5e-6)))
        checks.append(dict(coarse=i,refined=z,
                  dV=z['collector_peak_V']-q['collector_peak_V'],
                  dtime_s=z['settled_trial_s']-q['settled_trial_s'],
                  dTVS_J=z['TVS_event_J']-q['TVS_event_J']))
    stat={mode:limits([q for q in raw if q['scope']['stack']==mode])
        for mode in ('pair','mixed','one short')}
    stat.update(prior_held=limits(hold),survivor=limits(survivor),
                refined=limits([x['refined'] for x in checks]),all_coarse=limits(raw))
    print('k3_series.py',stat['all_coarse'],stat['refined'],flush=True)
    sources=[Path(__file__),*[Path(__file__).with_name(n+'.py')
        for n in ('k3','k3_high','k3_transients')],E/'k3-high.json',k.W/'tools/check_reverb_flyback.py',
        k.W/'simulation/reverb-coil-release.json',k.W/'control-switching/contract.json']
    result=dict(hardware_verified=False,native_change=False,comparison_V=VCEO,settle_target_s=TARGET,
        candidate='Two series unidirectional SMBJ18A devices with cathodes toward Q2 collector. Common junction floats.',
        assumptions='Aggregate 0.2 ohm series pulse slope. Bounds per die from k3_high. One surviving part uses the original slope. No voltage sharing credit. Exclude both suppressors shorted, Q2 shorted, and no clamp with both diode paths open.',
        sources={str(p.relative_to(k.W)):sha256(p.read_bytes()).hexdigest() for p in sources},
        summary=stat,bounds=bounds,checks=checks,rows=raw)
    (E/'k3-series.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    assert all(not r['held'] and not r['late'] and r['max_V']<VCEO for label,r in stat.items() if label!='prior_held')
    assert all(r['late']==0 for r in bounds.values())


if __name__=='__main__':
    build()
