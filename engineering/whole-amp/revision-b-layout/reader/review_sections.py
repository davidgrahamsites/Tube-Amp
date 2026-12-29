"""Roll component powers and temperatures up to one circuit sheet. Keep copper separate."""
from pathlib import Path
import json
import sys
from math import fsum
import review_fields as fields
from review_fields import plan,read,sha,E
import contributions as base

INPUT=E/'review-device-inputs.json'
OUT=E/'review-sections.js'


def sections(locations,rows):
    groups,index=base.circuit_index()
    for ref,original in (('R146','R21'),('R145','R22')):
        assert ref not in index and index[original]=='main-06'
        index[ref]=index[original]
        groups[index[ref]]['refs'].append(ref)
        for values in rows.values():
            x=values['parts']
            assert x[ref]['inputs']['original']==original and x[ref]['type']=='pair'
            assert x[ref]['W']==x[original]['W']and x[ref]['A']==x[original]['A']
    assert len(groups)==50 and len(index)==432
    refs={k:t for t,v in locations.items()for k in v['parts']}
    assert sum(len(x['refs'])for x in groups.values())==len(index)
    assert refs=={k:groups[i]['board']for k,i in index.items()}
    return groups


def record(tag,inputs,groups,modes):
    x=inputs['parts']
    lands={}
    files={}
    for mode in modes:
        path=E/f'review-wide-{mode}-0.5-{tag}-nominal.json'
        r=read(path)
        assert not r['release'] and not r['hardware_verified']
        assert r['step_mm']==.5 and (r['signal'],r['mode'],r['state'])==(tag,mode,'nominal')
        assert r['boards']==inputs['boards'] and r['circuit']==inputs['circuit']
        z=r['result']
        assert abs(z['watts']['device']-inputs['device_W'])<1.e-9
        assert abs(z['watts']['net_in']-fsum(z['local_W'].values())-inputs['device_W'])<1.e-8
        lands[mode]=z['land_C']
        assert set(lands[mode])==set(x)
        files[mode]=sha(path)
    result={}
    for k,g in groups.items():
        ids=g['refs']
        unknown=[r for r in ids if x[r]['type']=='open']
        copper=[r for r in ids if x[r]['type']=='copper']
        active=[r for r in ids if x[r]['W']is not None]
        assert set(active).isdisjoint(unknown+copper)
        assert len(active)+len(unknown)+len(copper)==len(ids)
        assert not copper or copper==['NT630']
        hot={mode:max(ids,key=lambda i:lands[mode][i]['peak_C'])for mode in modes}
        high=max(active,key=lambda i:x[i]['W'],default=None)
        total=fsum(x[r]['W']for r in active)if active else None
        result[k]=dict(W=total,assigned=len(active),unknown=unknown,
               source=high if high and x[high]['W']>0 else None,hot=hot,
               peak_C={mode:lands[mode][ref]['peak_C']for mode,ref in hot.items()})
    covered=sum(r['assigned']for r in result.values())
    pending=sum(len(r['unknown'])for r in result.values())
    watts=fsum(r['W']for r in result.values()if r['W']is not None)
    assert (covered,pending)==(378,53)
    assert abs(watts-inputs['device_W'])<1.e-9
    return dict(assigned_W=watts,sections=result,pending=pending,assigned=covered,sources=files)


def run(pilot):
    d=read(INPUT)
    assert not d['release']and not d['hardware_verified']
    rows=d['records']
    assert d['plan']==plan.validate(rows,plan.reference())
    groups=sections(fields.layout(),rows)
    modes=['target'] if pilot else ['target','shielded']
    out={t:record(t,rows[t],groups,modes)for t in plan.TAGS}
    assert len(out)==24
    sources=[Path(__file__),INPUT,Path(base.__file__),Path(fields.__file__),Path(plan.__file__)]
    payload=dict(inputs={p.name:sha(p)for p in sources},groups=groups,loads=out,
         release=False,hardware_verified=False,pilot=pilot)
    text='window.sheetHeat='+json.dumps(payload,allow_nan=False,ensure_ascii=False,separators=(',',':'))+';\n'
    if not pilot:
        if '--check'in sys.argv:assert text==OUT.read_text()
        else:OUT.write_text(text)
    print('review_sections.py',len(out),len(groups),len(out)*len(groups)*len(modes),len(text),'bytes')
    for a,b in [('325-quiet-64','325-drive-64'),('0-quiet-64','102-quiet-64')]:
        A,B=[out[k]['sections']for k in (a,b)]
        change=lambda k:(B[k]['W'] or 0.)-(A[k]['W'] or 0.)
        print(a,b,[(groups[k]['title'],round(change(k),6))for k in sorted(groups,key=change,reverse=True)[:4]])


if __name__=='__main__':run('--pilot'in sys.argv)
