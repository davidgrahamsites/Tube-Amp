"""Reproduce and summarize the five paired-display runs. No device access."""
import csv
import json
from pathlib import Path
import sys
from math import log10
from five_fit import step
from fit_input import save_table

FREQUENCIES=[1000,200,82,40,20]
LEVELS=[200,358,500,710,850,1000,200]


def check_states(root):
    for key in ['before','after']:
        pair=json.loads((root/(key+'.json')).read_text())
        assert [r['channel'] for r in pair]==[1,2] and not any(r['outputOn'] for r in pair)
    independent=json.loads((root/'independent.jsonl').read_text())['reading']
    assert [r['channel'] for r in independent]==[1,2] and not any(r['outputOn'] for r in independent)
    assert independent[0]['frequencyHz']==1000 and independent[0]['amplitude']==.200


def read_all(root,preview=False):
    frequencies=[40,20] if (root/'bass.flag').exists() else FREQUENCIES
    plan=list(csv.DictReader((root/'schedule.csv').open()))
    assert [(int(i['hz']),int(i['mv'])) for i in plan]==[(hz,v) for hz in frequencies for v in LEVELS]
    log=(root/'live.log').read_text() if not preview else ''
    if not preview:check_states(root)
    allrows=[]
    screens=[]
    seen=set()
    for hz in frequencies:
        held=False
        peak=-1000.
        for j,mv in enumerate(LEVELS,1):
            code=f'{hz}-{j}'
            file=root/(code+'-fit.json')
            if preview and not file.exists(): continue
            if held and j<7:
                assert not file.exists()
                continue
            actual=step(root,code)
            original=json.loads(file.read_text())
            assert actual['hz']==hz and actual['mv']==mv and actual['step']==code
            assert abs(actual['db']-original['db'])<1.e-8 and actual['flags']==original['flags']
            if not preview: assert 'Both OFF after '+code+'.' in log
            frames=actual.pop('frames')
            for view in frames:
                dup=view['digest'] in seen
                seen.add(view['digest'])
                screens.append(dict(step=code,duplicate=dup,**view))
            if actual['flags']:held=True
            peak=max(peak,actual['db'])
            values=[f['vpp'] for f in frames]
            allrows.append(dict(**actual,return_check=(j==7),peak_drop_db=actual['db']-peak,
                                frame_spread_db=20*log10(max(values)/min(values)),
                                fit_delta_db=max(abs(20*log10(v['vpp']/v['plain_vpp'])) for v in frames),
                                rms_residual_V=max(f['residual'] for f in frames)))
    return allrows,screens


def summary(records):
    rows=[]
    for hz in FREQUENCIES:
        ramp=[q for q in records if q['hz']==hz and not q['return_check']]
        if not ramp:continue
        first,last=ramp[0],ramp[-1]
        ref=next((q for q in records if q['hz']==hz and q['return_check']),None)
        check=ref['db'] if ref else None
        rows.append(dict(hz=hz,reference_vpp=first['vpp'],highest_source_mVpp=last['mv'],
                    last_vpp=last['vpp'],last_vrms=last['vrms'],relative_db=last['db'],
                    last_vs_500_db=20*log10((last['vpp']/last['mv'])/(ramp[2]['vpp']/500)) if len(ramp)>=3 else None,
                    last_vs_return_db=last['db']-check if ref else None,return_db=check,
                    minimum_db=min(r['db'] for r in ramp),maximum_db=max(r['db'] for r in ramp),
                    worst_drop_from_peak_db=min(r['peak_drop_db'] for r in ramp),
                    pair_power_mW=1000*last['vrms']**2/49700,flags=last['flags'],last_step=last['step']))
    return rows


if __name__=='__main__':
    folder=Path(sys.argv[1])
    partial='--preview' in sys.argv[2:]
    points,frames=read_all(folder,partial)
    sums=summary(points)
    for r in sums:
        print('%4d Hz %d mVpp %7.3f Vpp %6.3f Vrms %+.3f dB, min %+.3f max %+.3f, return %s %s'%(
            r['hz'],r['highest_source_mVpp'],r['last_vpp'],r['last_vrms'],r['relative_db'],
            r['minimum_db'],r['maximum_db'],str(r['return_db'])[:7],r['flags']))
    print(len(points),'groups,',len(frames),'screens,',sum(f['duplicate'] for f in frames),'duplicates')
    if not partial:
        save_table(folder/'points.csv',points)
        save_table(folder/'summary.csv',sums)
        save_table(folder/'frames.csv',frames)
