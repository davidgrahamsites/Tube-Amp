"""Check three tones with the identical calibrated circuit for each selection."""
from pathlib import Path
from itertools import permutations
import sys
import json
import fixed_specimen as fixed
import case_budget as draw
from fixed_specimen import read,sha,v,review

OUT=review.E/'fixed-audio.json'
GROUPS=list(permutations(fixed.STEPS,2))


def suite(folder,groups):
    app=v.Session(folder)
    doc=read(fixed.SOURCE)
    assert app.fb==doc['reported'] and app.inputs==doc['generator']
    original={r['case']:r for r in doc['cases']}
    assert len(original)==len({x['fit']['final']for x in original.values()})==54
    follow={}
    for a,b in groups:
        for source,q in fixed.cases(a,b):
            record=app.get(q,True)
            fixed.check(source,record)
            assert source==original[source['case']]
            key=(source['case'],b)
            assert key not in follow
            follow[key]=record
    assert len(follow)==len(groups)*18
    return original,follow


def resolve(folder):
    original,follow=suite(folder,GROUPS)
    pairs={}
    blocks=[]
    ids=set()
    for name,r in original.items():
        hz0=r['request']['hz']
        trials=[]
        for hz in fixed.STEPS:
            record=r if hz==hz0 else follow[name,hz]
            assert record['fit']['final']==r['fit']['final']and record['request']['hz']==hz
            assert record['fit']['transient'] not in ids
            ids.add(record['fit']['transient'])
            key=f'{name}@{hz}'
            pairs[key]=record
            values=review.check(record)
            trials.append(dict(key=key,hz=hz,base=(hz0==hz),values=values))
        blocks.append(dict(original=name,selected_Hz=hz0,circuit=r['fit']['final'],measurements=trials,
                         lowest_V=min(x['values']['margin_V']for x in trials)))
    assert len(ids)==len(pairs)==162
    by_tone={}
    for hz in fixed.STEPS:
        for selected in fixed.STEPS:
            group={k:r for k,r in pairs.items()if r['request']['hz']==hz and r['request'].get('anchor_Hz',hz)==selected}
            assert len(group)==18
            core=draw.summary(group)
            by_tone[f'{selected}-{hz}']={k:core[k]for k in ('total','minimum','pass_voltage','within','branch_cases')}
    return dict(source=sha(fixed.SOURCE),inputs={p.name:sha(p)for p in map(Path,[__file__,fixed.__file__,draw.__file__])},
        rows=blocks,records=list(follow.values()),groups=by_tone,aggregate=draw.summary(pairs),
        release=False,hardware_verified=False,
        method='Hold the selected component values, drift, transformer and gain constant. At the two added tones change the stimulus and maximum step only. Use all 54 selections once at each tone. Keep the 12 alternative current assumptions per tone separate from the voltage verdict.')


if __name__=='__main__':
    folder=Path(sys.argv[1])
    if '--one'in sys.argv:
        primary,extra=suite(folder,[(20000,1000)])
        results=draw.summary({k:r for (k,hz),r in extra.items()})
    else:
        d=resolve(folder)
        if '--check'in sys.argv:assert d==read(OUT)
        else:OUT.write_text(json.dumps(d,allow_nan=False,indent=1)+'\n')
        results=d['aggregate']
    print('fixed_review.py',results['total'],results['pass_voltage'],results['worst']['peak'],
          results['within'],results['minimum'])
