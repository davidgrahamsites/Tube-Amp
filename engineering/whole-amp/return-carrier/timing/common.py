"""Apply one fixed pair of physical bank totals per winding, independent of field and resistor corner."""
from pathlib import Path
from unittest.mock import patch
import json,sys
import center as cal
from center import m,b,ad,rm,sha,read,HERE
from board_spice import bound


def identify(work):
    doc=read(cal.FIELDS)
    data=read(cal.OUT)
    inputs={**b.STAMP,**{p.name:sha(p)for p in (Path(__file__),Path(cal.__file__),cal.FIELDS,cal.OUT)}}
    assert all(data['source'][k]==inputs[k] for k in (cal.FIELDS.name,'center.py','board_spice.py','adjust.py'))
    for i in range(1,19):
        f=work/'grade-set'/f'g{i:02}-20000.json'
        assert data['source'][f.name]==sha(f)
    for key in ('low','high'):
        f=m.R/'evidence'/f'held-bound-{key}-600-720.json'
        assert data['source'][f.name]==sha(f)
    assert data['numerical_estimate_only'] and len(data['sweep'])==351
    assert not any(d[k]for d in (doc,data) for k in ('release','hardware_verified','operation_authorized'))
    assert len(doc['scenes'])==25
    return inputs,doc,data


def design(work,doc,table,model,member):
    assert model in cal.SET
    branches=cal.ports(doc,model)
    q=m.bank.BASE[member-1]
    center,=[r for r in table if r['shunt_pF']==q['pf'] and r['low_ohm']==q['low']]
    def physical(goal,selected):
        assert selected==branches and goal==center['goal_pF'][1]
        return list(center['adjustment_pF'])
    # Reuse the board adapter. Provide the fixed physical setting instead of a per-case fit.
    with patch.object(ad,'load',return_value=branches),patch.object(ad,'fit',physical):
        source,pcb=b.build(work,member,model,'local')
    pcb['strategy']='common-banks'
    assert [pcb['Cf_bank_pF'],pcb['Cg_bank_pF']]==center['banks_pF']
    assert pcb['branches_pF']==doc['branches_pF'][model]
    request,fit,net=source
    assert 110.6<fit['trim_ohm']<4359.4 and request['grade']=='three'
    baseline=read(work/'grade-set'/f"g{member:02}-{q['hz']}.json")
    assert request==baseline['request']
    for i,name in enumerate(('Clpfb','Clpg')):
        goal=center['goal_pF'][i]
        for state,width in [('before',.0005),('after',.0023)]:
            original=baseline['fit']['corner'][state][5+i]
            actual=fit['corner'][state][5+i]
            assert abs((actual-original)*1e12-center['adjustment_pF'][i])<1.e-8
            assert abs(actual*1.e12-center['banks_pF'][i])<=width*goal+1.e-8
    return source,pcb


def check_result(result,hz,count):
    lo,hi=rm.LIMITS[str(hz)]
    assert result['limits_V']==[lo,hi] and result['checked_cycles']==count-17
    levels=result['levels']
    assert levels[0]['cycle']==18 and levels[-1]['cycle']==count
    assert [r['cycle'] for r in levels]==sorted({i for j in (18,36,72,180,240,360,540,720,count)
                                            if j<=count for i in (j-1,j) if i>=18})
    for r in [*levels,result['minimum'],result['maximum']]:
        assert 18<=r['cycle']<=count
        assert r['margin_V']==min(r['peak_V']-lo,hi-r['peak_V'])
    assert result['minimum']['margin_V']<=min(z['margin_V']for z in levels)
    assert max(abs(j['error_W']) for j in result['loads'])<.001


def run(work,basis,key,check):
    inputs,doc,data=basis
    model,k,h,n,c=key.split(':')
    member,hz,n,count=map(int,(k,h,n,c))
    assert 1<=member<=54 and hz in m.TONES and n in (600,1200,2400) and count in (18,36,180,360,720)
    assert n*count<=432000
    root=work/'t05-common'
    assert HERE.parents[3] not in root.resolve().parents
    root.mkdir(exist_ok=True)
    address=root/(key.replace(':','-')+'.json')
    source,pcb=design(work,doc,data['table'],model,member)
    q,deck=m.tone(source,hz)
    q['steps']=n
    expected=dict(case=key,inputs=inputs,pcb=pcb,request=q,fit=source[1],cycles=count,member=member,
            fixture=rm.fixture_hash(deck),hardware_verified=False,operation_authorized=False,release=False)
    if not check and not address.exists():
        print('common.py start',key,source[1]['trim_ohm'],pcb['offset_pF'],flush=True)
        result=bound.solve.measure(deck,q,n,count)
        for row in result['loads']:
            bound.split(q,row)
        tmp=address.with_suffix('.partial')
        tmp.write_text(json.dumps(dict(expected,result=result),allow_nan=False,separators=(',',':'))+'\n')
        tmp.replace(address)
    saved=read(address)
    result=saved.pop('result')
    assert saved==json.loads(json.dumps(expected,allow_nan=False))
    check_result(result,hz,count)
    print('common.py verified',key,result['minimum']['margin_V'],result['levels'][-1]['margin_V'],flush=True)


if __name__=='__main__':
    assert __debug__
    work=Path(sys.argv[1])
    basis=identify(work)
    for key in sys.argv[2:]:
        if key!='--check':run(work,basis,key,'--check' in sys.argv)
