"""Use the 720-cycle measurements from the numerical model to re-center the tightest 20 kHz pair."""
from pathlib import Path
import sys,json
import numpy as np
import board_spice as b
import adjust as ad
from field_source import HERE
from board_spice import sha,read,m,rm

E=HERE/'evidence'
FIELDS=E/'fields.json'
OUT=E/'centers.json'
SET=('lighter','bare','center','masked','heavier')


def records(work):
    data=read(FIELDS)
    assert not data['hardware_verified'] and not data['release'] and not data['operation_authorized']
    assert all(data['sources'][k]==v for k,v in ad.scope().items())
    banks=data['fit']
    circuits=[read(work/'grade-set'/f'g{i:02}-20000.json') for i in range(1,19)]
    held=[read(m.R/'evidence'/f'held-bound-{k}-600-720.json') for k in ('low','high')]
    for i,entry in enumerate(circuits):
        q=entry['request']
        v=banks[i//2]
        assert entry['member']==i+1 and q['side']==i%2 and q['hz']==20000
        assert [q['pf'],q['low'],q['Cf_pF'],q['Cg_pF']]==[v['shunt_pF'],v['low_ohm'],*v['goal_pF']]
        assert q['grade']=='three' and q['allowance']['track']==.006
        assert not entry['hardware_verified'] and not entry['release']
        if i<2:
            assert entry['fit']==held[i]['fit'] and entry['request']==held[i]['request']
            assert held[i]['results']['checked_cycles']==703
    return data,circuits,held


def ports(doc,case):
    rows=doc['branches_pF'][case]
    assert len(rows)==21 and min(v for i,j,v in rows)>=0
    return {(i,j):v for i,j,v in rows}


def corners(circuit,held):
    q=circuit['request']
    side=q['side']
    source=held[side]['results'] if circuit['member']<=2 else circuit['result']
    x=source['minimum']
    assert x['margin_V']==min(x['peak_V']-source['limits_V'][0],source['limits_V'][1]-x['peak_V'])
    return source['limits_V'],x['cycle'],x['peak_V']


def prediction(circuit,held,branches,offset):
    # Hold the existing before/after errors in pF. Keep the same feedback resistor drift.
    fit=circuit['fit']
    q=circuit['request']
    cold,hot=(fit['corner'][k]for k in ('before','after'))
    sign=2*q['side']-1
    ref=abs(ad.response(1000,cold,branches,offset)/ad.response(1000,cold,{}))
    active=abs(ad.response(20000,hot,branches,offset)/ad.response(20000,hot,{}))
    gain=1+46000./fit['initial_leg_ohm']
    leg=46000./(gain/ref-1.)
    trim=leg-9100.
    assert 110.6<trim<4359.4
    assert abs(fit['rf_ohm']-46000.*(1+sign*.0006))<1.e-8
    adjusted=9100.*(1-sign*.0006)+trim*(1-sign*.006)
    ratio=active*(1+fit['rf_ohm']/adjusted)/(1+fit['rf_ohm']/fit['final_leg_ohm'])
    (lo,hi),cycle,v=corners(circuit,held)
    predicted=v*ratio
    return dict(member=circuit['member'],cycle=cycle,input_V=v,estimate_V=float(predicted),
                trim_ohm=float(trim),margin_V=float(min(predicted-lo,hi-predicted)))


def study(work):
    doc,assemblies,held=records(work)
    for i,q in enumerate(assemblies):
        same=prediction(q,held,{},[0.,0.])
        assert abs(same['estimate_V']-same['input_V'])<2.e-11
    def trial(dx):
        result=[]
        for k in SET:
            branches=ports(doc,k)
            for i,x in enumerate(assemblies[:2]):
                df,dg=doc['fit'][0]['common_adjust_pF']
                result.append(dict(model=k,**prediction(x,held,branches,[df,dg+dx])))
        worst=min(result,key=lambda q:q['margin_V'])
        return dict(increment_pF=dx,edge=worst,rows=result)
    sweep=[trial(round(i*.01,2)) for i in range(-50,301)]
    pick=max(sweep,key=lambda r:r['edge']['margin_V'])
    assert .1<pick['increment_pF']<2.9
    assert pick['edge']['margin_V']>sweep[50]['edge']['margin_V']
    assert sweep[50]['increment_pF']==0.
    predictions=[]
    for i,v in enumerate(doc['fit']):
        df,dg=v['common_adjust_pF']
        dx=pick['increment_pF'] if i==0 else 0.
        offsets=[df,dg+dx]
        estimates=[]
        for key in SET:
            branches=ports(doc,key)
            for assembly in assemblies[i*2:i*2+2]:
                estimates.append(dict(model=key,**prediction(assembly,held,branches,offsets)))
        predictions.append(dict(shunt_pF=v['shunt_pF'],low_ohm=v['low_ohm'],goal_pF=v['goal_pF'],
            adjustment_pF=offsets,increment_pF=dx,banks_pF=[1200.+df,v['goal_pF'][1]+offsets[1]],
            minimum=min(estimates,key=lambda x:x['margin_V']),screen=estimates))
    assert len(predictions)==9 and len(sweep)==351
    files=[Path(__file__),FIELDS,Path(b.__file__),Path(ad.__file__)]
    files.extend(m.R/'evidence'/f'held-bound-{k}-600-720.json' for k in ('low','high'))
    files.extend(work/'grade-set'/f'g{i:02}-20000.json' for i in range(1,19))
    return dict(source={f.name:sha(f) for f in files},sweep=[{k:r[k]for k in ('increment_pF','edge')}for r in sweep],
         unchanged=sweep[50],selected=pick,table=predictions,numerical_estimate_only=True,hardware_verified=False,
         operation_authorized=False,release=False)


if __name__=='__main__':
    assert __debug__
    data=study(Path(sys.argv[1]))
    if '--check' not in sys.argv:
        OUT.write_text(json.dumps(data,allow_nan=False,separators=(',',':'))+'\n')
    assert read(OUT)==data
    for r in data['table']:
        print('center.py',r['goal_pF'][1],r['banks_pF'],r['minimum']['model'],r['minimum']['margin_V'])
