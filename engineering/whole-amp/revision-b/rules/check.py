"""Test the pair counts, branch integrity, physical units, limiting examples and holds."""
from math import isclose
import json

from geometry import E,sha
from metal import target,track_mohm,via_mohm
from spacing import geometry_gap,pair
from duty import duty
import audit
import conductor


def verify():
    a,pairs=audit.audit()
    final=json.loads((E/'insulation.json').read_text())
    assert final.pop('gaps_sha256')==sha(E/'package-gaps.csv')
    assert json.loads(json.dumps(a))==final
    assert len(pairs)==1346
    names=sum((len(v['named']) for v in a['boards'].values()),0)
    assert names==259
    assert sum(len(v['open_pins']) for v in a['boards'].values())==32
    assert sum(sum(v['pair_matrix'].values()) for v in a['boards'].values())==11892
    assert sum(len(v['missing']) for v in a['boards'].values())==35
    hot=[p for p in pairs if 'surface' in p['disposition']]
    assert len(hot)==41 and len({p['ref'] for p in hot})==15
    assert sum('air' in p['disposition'] for p in hot)==35
    assert sum(p['ref']=='U210' for p in hot)==23
    assert sum(p['ref']=='U210' and 'unused' in p['disposition'] for p in hot)==13
    assert all(p['gap_mm']==.2 for p in hot if p['ref']=='U210')
    assert pair('red','red')['surface_mm']==8 and pair('bulk','mid')['screen']=='outside'
    assert pair('red','bulk')==pair('bulk','red')
    assert geometry_gap((0,0,2,2,1),(3,4,2,2,1))==3
    assert geometry_gap((0,0,2,2,0),(5,6,2,2,0))==5
    assert geometry_gap((0,0,2,2,.5),(1,0,2,2,0))==0
    # Confirm unexpected and omitted net checks fail independently.
    for problem in ('omit','add'):
        rows,_,_=audit.observed('main')
        for r in rows:
            for k,v in r['pins'].items():
                if v=='CL_HALF':
                    r['pins'][k]='CL_HIGH' if problem=='omit' else 'UNKNOWN'
        try:
            audit.inventory(rows,'main',{})
        except AssertionError:
            continue
        raise RuntimeError('Unclassified nets must stop the check.')
    read=conductor.Read()
    records,annular=conductor.compare(read)
    payload=json.loads((E/'conductor.json').read_text())
    assert sha(E/'conductor-ledger.csv')==payload['ledger_sha256']
    assert payload['annular']==annular
    assert sum(v['plated_holes'] for v in annular.values())==672
    assert sum(len(v['under_0254']) for v in annular.values())==10
    assert all(not x['release'] for x in records)
    assert len([x for x in records if x['assumed_A']])==61
    dis=[v for v in records if v['duty']=='discharge']
    assert {v['net'] for v in dis}=={f'BLEED_{leg}{i}' for leg in 'AB' for i in (1,2,3)}
    assert all(v['drawing']=='power' and len(v['positions'].split())==2 for v in dis)
    assert duty('main','OT_4','damper')=='kelvin'
    for k,v in payload['source_sha256'].items():
        assert sha(E/k)==v,k
    assert abs(track_mohm(1000,1,1000,20,0)-17.24)<1e-10
    assert isclose(via_mohm(),1.98928495058885)
    assert target(.1,500,296.1566,30,.8,3)['minimum_drawing_mm']==.8
    assert target(.1,500,296.1566,30,.8,3,15)['minimum_drawing_mm']==.81
    assert not target(1.5,2.9,20,60,barrels=2)['fit']
    assert not target(5.1,500,20,60)['fit']
    assert payload['regulators']['added'][-1]['within']==128
    assert isclose(max(r['R151_W'] for r in payload['fixed_tap']['data'] if r['hz']==20000),14.91383,rel_tol=1e-6)
    assert isclose(max(r['short_with_leads_A'] for r in payload['fixed_tap']['data'] if r['hz']==20000),3.161894,rel_tol=1e-6)
    assert not any(payload[t] for t in ('release','pcb_authorized','hardware_verified'))
    print('Checked 484 components, 259 nets, 32 open pins, 11892 pairs, 1346 gaps and 672 holes.')
    print('Verified holds, input hashes, hot feed comparisons, tap load and negative controls.')


if __name__=='__main__':verify()
