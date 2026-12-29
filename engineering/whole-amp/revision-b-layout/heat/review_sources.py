"""Assign electrical power to each physical part on the revised Main, Power and Reverb boards."""
from collections import Counter
from pathlib import Path
import sys
import json
import review_heat as h
import review_cases as plan
from review_heat import E,read,sha

OUT=E/'review-device-inputs.json'
SPLITS={'R21':'R146','R22':'R145'}


def expand(rows):
    entries=rows.copy()
    for ref,peer in SPLITS.items():
        a=rows[ref]
        assert peer not in rows and a['type']=='wave'
        assert abs(a['W']-a['A']**2*100000)<1.e-7
        for key in (ref,peer):
            entries[key]=dict(W=a['W']/2,A=a['A']/2,type='pair',inputs=dict(original=ref,ohm=200000),
              note=f'Two equal 200 kΩ resistors share the original {ref} branch. Each takes half the branch current and half the power.')
    assert len(entries)==432
    assert all(a['W'] is None if a['type']in ('open','copper') else a['W']>=0 for a in entries.values())
    return entries


def one(root,doc):
    tag=doc['signal']
    s,event,origin=h.inputs(root,tag)
    assert event is None and doc['bridge_input']==h.sha_bytes(s.bridge) and doc['circuit']==h.full(s)
    assert not doc['release'] and not doc['hardware_verified']
    assert doc['inputs']==h.hashes(h.dependencies('wide',origin))
    rows=expand(s.lands)
    result=doc['result']
    assert set(rows)==set(result['land_C'])
    assert all(rows[k]['W']==result['devices'][k]['power_W']for k in h.GROUP)
    watts=sum(a['W']or 0. for a in rows.values())
    assert abs(watts-result['watts']['device'])<1.e-9
    assert abs(watts+sum(result['local_W'].values())-result['watts']['net_in'])<1.e-8
    count=dict(Counter(a['type']for a in rows.values()))
    assert count['open']==53 and count['copper']==1 and count['pair']==4
    print('review_sources.py',tag,len(rows),watts,flush=True)
    return dict(circuit=doc['circuit'],bridge_input=doc['bridge_input'],boards=doc['boards'],
           device_W=watts,parts=rows,coverage=count)


def run(root):
    records={}
    sources={}
    paths=[E/f'review-wide-target-1-{k}-nominal.json'for k in plan.TAGS]
    cases=plan.reference()
    for f in paths:
        doc=read(f)
        tag=doc['signal']
        assert f.name==f'review-wide-target-1-{tag}-nominal.json'and tag not in records
        records[tag]=one(root,doc)
        sources[f.name]=sha(f)
    return dict(records=records,sources=sources,plan=plan.validate(records,cases),reader=sha(Path(__file__)),hardware_verified=False,
        release=False,method='Keep the same electrical input table for both cooling cases. Divide R21 and R22 across the two physical pairs. Keep open losses blank and the NT630 junction in the copper maps. Exclude speaker, valve and other off-board heat from the part sum.')


if __name__=='__main__':
    doc=run(Path(sys.argv[1]))
    if '--check'in sys.argv:assert doc==read(OUT)
    else:OUT.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
