"""Build and run an isolated copy of the fitted return with the PCB shunts and coupling paths."""
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
import json,sys
import adjust
from field_source import PINS,HERE,scope
sys.path.insert(0,str(HERE.parent.parent/'revision-b/fit-set'))
import fit_model as m
from fit_model import rm,bound,read,sha
from estimate import transfer

STAMP={**m.STAMP,**scope(),**{p.name:sha(p) for p in
       [Path(__file__),HERE/'field_source.py',HERE/'adjust.py']}}


def add(net,branches):
    original='Xfilter pluslp eq2_out eqv 0 eq2_out TLV9152'
    assert net.count(original)==1 and 'Cpcb' not in net
    new=[]
    for (a,b),v in branches.items():
        assert v>=0 and a!=b
        if v>0:
            new.append(f'Cpcb{len(new)+1:02d} {PINS[a]} {PINS[b]} {v*1e-12:.14g}')
    assert len(new)==21
    fragment='\n'.join(new)+'\n'
    result=net.replace(original,fragment+original)
    assert result.replace(fragment,'')==net
    return result


def build(work,member,model,strategy):
    assert 1<=member<=54
    branches=adjust.load(work,model)
    base=m.bank.BASE[member-1]
    target=784. if (base['pf'],base['low'])==(1000,.7) else base['Cg_pF']
    nominal=adjust.nominal(target)
    for hz in m.TONES:
        assert abs(abs(adjust.response(hz,nominal,{}))-transfer(hz,nominal))<1e-14
    if strategy=='raw':
        offsets=[0.,0.]
    elif strategy=='center':
        offsets=adjust.fit(target,adjust.load(work,'center'))
    elif strategy=='local':
        offsets=adjust.fit(target,branches)
    elif strategy=='plane':
        offsets=[0.,-branches['LP_IN','GND']]
    else:
        raise ValueError(strategy)
    original=bound.r.ends
    def ends(grade,hz,cf,cg):
        rows=original(grade,hz,cf,cg)
        if grade!='three':
            return rows
        rows=deepcopy(rows)
        assert cf==1200 and cg==target
        for row in rows:
            for side in ('before','after'):
                for i,delta in enumerate(offsets,5):
                    row[side][i]+=delta*1e-12
                    assert 700.e-12 < row[side][i] < 1210.e-12
            # The earlier selector is unchanged. Report the fresh calculation separately.
            row.pop('proxy')
        return rows
    def wire(q,cold,hot,deck):
        return tuple(add(net,branches) for net in m.split(q,cold,hot,deck))
    with patch.object(bound.r,'ends',ends):
        q,cal,net=bound.r.build(work,'selected',member,'three',cg=784.,wire=wire)
    assert q['Cg_pF']==target and q['Cf_pF']==1200.
    prior=original('three',q['hz'],1200.,target)[q['side']]
    for side in ('before','after'):
        for j,x in enumerate(prior[side]):
            expected=x+(offsets[j-5]*1e-12 if j in (5,6) else 0.)
            assert cal['corner'][side][j]==expected
    for n,index in [('Clpfb',5),('Clpg',6)]:
        line,=[t for t in net.splitlines() if t.startswith(n+' ')]
        assert abs(float(line.split()[-1])-cal['corner']['after'][index])<1e-19
    assert rm.fixture_hash(net)==cal['transient'] and abs(cal['initial_Vrms']-rm.TARGET)<1.e-6
    pcb=dict(strategy=strategy,model=model,offset_pF=offsets,Cf_bank_pF=1200.+offsets[0],
             Cg_bank_pF=target+offsets[1],branches_pF=[[a,b,v] for (a,b),v in branches.items()],
             nominal_ratio=adjust.compare(nominal,branches,offsets))
    return (q,cal,net),pcb


def run(work,case,check):
    model,strategy,index,hz,n,count=case.split(':')
    member,hz,n,count=map(int,(index,hz,n,count))
    assert hz in m.TONES and 600<=n<=4800 and 18<=count<=720
    root=work/'t05-boardsim'
    assert HERE.parents[3] not in root.resolve().parents
    root.mkdir(exist_ok=True)
    out=root/(case.replace(':','-')+'.json')
    source,pcb=build(work,member,model,strategy)
    q,d=m.tone(source,hz)
    q['steps']=n
    cal=source[1]
    fixed=dict(case=case,source=STAMP,request=q,fit=cal,pcb=pcb,cycles=count,fixture=rm.fixture_hash(d),
               release=False,hardware_verified=False,operation_authorized=False)
    if not check and not out.exists():
        print('board_spice.py start',case,cal['trim_ohm'],pcb['offset_pF'],flush=True)
        z=bound.solve.measure(d,q,n,count)
        for r in z['loads']:
            bound.split(q,r)
        tmp=out.with_suffix('.partial')
        tmp.write_text(json.dumps(dict(fixed,result=z),allow_nan=False,separators=(',',':'))+'\n')
        tmp.replace(out)
    record=read(out)
    data=record.pop('result')
    assert record==json.loads(json.dumps(fixed,allow_nan=False))
    assert tuple(data['limits_V'])==tuple(rm.LIMITS[str(hz)])
    assert data['checked_cycles']==count-17 and len(data['levels'])==count-17
    assert [x['cycle'] for x in data['levels']]==list(range(18,count+1))
    for x in data['levels']:
        lo,hi=data['limits_V']
        assert abs(min(x['peak_V']-lo,hi-x['peak_V'])-x['margin_V'])<1.e-9
    print('board_spice.py verified',case,data['levels'][-1]['peak_V'],data['minimum']['margin_V'],flush=True)


if __name__=='__main__':
    assert __debug__
    for item in sys.argv[2:]:
        if item!='--check':
            run(Path(sys.argv[1]),item,'--check' in sys.argv)
