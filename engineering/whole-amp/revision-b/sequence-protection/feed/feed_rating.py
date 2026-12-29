"""Run the independent 132 V warm rating and opening checks with new gate feeds."""
from pathlib import Path
import sys
from feed_fixture import c,steady,changed,stamp

def one(root,steps,verify):
    name=f'rated-{steps}.json'
    original=c.ph.read(c.divider.STORE/name)
    steady.check(root,original,steps)
    info=stamp(__file__,c.divider.STORE/name)
    with changed():
        if verify:
            result=c.ph.read(c.STORE/name)
        else:
            result=steady.solve(root,steps)
            result.update(info)
        steady.check(root,result,steps)
    assert all(result[k]==v for k,v in info.items())
    assert result['candidate']!=original['candidate']
    assert result['reference']==original['reference']
    assert result['rating']['initial_slow_nodes_V']==original['rating']['initial_slow_nodes_V']
    c.write(name,result,verify)
    return result

def compare(root,verify):
    records=[c.ph.read(c.STORE/f'rated-{n}.json')for n in (128,256)]
    rows=[]
    with changed():
        for d in records:
            steady.check(root,d,d['steps'])
            name=f"rated-{d['steps']}.json"
            ctrl=c.ph.read(c.divider.STORE/name)
            info=stamp(__file__,c.divider.STORE/name)
            assert all(d[k]==v for k,v in info.items())
            p=steady.rating.power
            x=d['current']['CB349']
            old=ctrl['current']['CB349']
            rows.append(dict(steps=d['steps'],accepted=d['samples'],candidate=d['candidate'],
                power_W=p(d['rating']),change_W=p(d['rating'])-p(ctrl['rating']),
                THD_pct=d['rating']['last_four_100ms'][-1]['distortion_pct'],
                openings_A=x['actual_A'],opening_A=x['bounds']['open_A'],
                change_A=x['bounds']['open_A']-old['bounds']['open_A'],
                limits={k:r['flags']for k,r in d['current'].items()}))
    checks=steady.rating.assess(*(d['rating']for d in records))
    trial=bool(checks['audio_and_winding_only']and not any(x for row in rows for x in row['limits'].values()))
    doc=dict(**c.FALSE,rows=rows,checks=checks,eligible_to_simulate_full_width=trial,
        sources=stamp(__file__,*[c.STORE/f'rated-{n}.json'for n in (128,256)]))
    c.write('pair.json',doc,verify)
    print('feed_rating.py',trial,[(d['power_W'],d['opening_A'])for d in rows],flush=True)
    return doc

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    root=Path(sys.argv[1])
    if '--preview'in sys.argv:
        with changed():
            for step in (128,256):
                net,row=steady.identity(root,step)
                assert 'RB1 IN RBMID 99000' in net and 'RLOW ADJ 0 48890' in net
                print('feed_rating.py dry',step,row['candidate'])
    else:
        verify='--check'in sys.argv
        for n in (128,256):one(root,n,verify)
        compare(root,verify)
