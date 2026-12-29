"""Check the two independent reservoir heat inputs on each installed board set."""
import gc,sys,json
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
import installed_cases as plan
from installed_cases import use,read,sha,HOLD
from assembly_cases import bank,heat
import review_can_ports as ports
HERE=Path(__file__).resolve().parent


def select(label):
    if label=='mated':return use
    assert label=='film'
    sys.path.insert(0,str(HERE.parent/'film-heat'))
    import film_circuit
    return film_circuit


def check(label,receipt,record):
    saved=read(label)
    assert all(saved[k]==v for k,v in receipt.items())
    data=saved['response']
    assert data['start_C'][:2]==[record['result']['land_C'][k]['mean_C']for k in ports.CANS]
    assert data['land_matrix_K_W']==data['response_K_W'][:2]and data['injection_W']==ports.PULSE==.25
    assert all(r['residual_W']<1.e-8 and abs(r['balance_W'])<1.e-6 for r in data['checks'])
    assert bool(data['direct'])==(receipt['signal']in ports.CONTROL)
    if data['direct']:assert data['direct']['difference_K']<1.e-5
    return data


def series(folder,model,mode,h,tags,verify):
    assert h in (.5,1.)and mode in ('target','shielded')
    assert ports.h is heat and len(ports.FIRST)==24 and set(tags)<=set(ports.FIRST)
    key=plan.stamp(model)
    with ExitStack()as stack:
        system=None
        for tag in tags:
            record,_=plan.solve(folder,mode,h,tag,'nominal',key,layout=model)
            file=plan.path_for(folder,mode,h,tag,'nominal',model)[0]
            s,event,origin=heat.inputs(folder,tag)
            assert event is None and len(origin)==1 and record['circuit']==heat.full(s)
            label=file.with_name('reservoir-'+file.name[5:])
            receipt=dict(heat_hash=sha(file),script=sha(Path(__file__)),solver=sha(Path(ports.__file__)),
                boards=record['boards'],signal=tag,mode=mode,step_mm=h,circuit=heat.full(s),
                source=origin[0].name,source_hash=sha(origin[0]),devices={k:s.lands[k]for k in ports.CANS},**HOLD)
            if not verify and not label.exists():
                if system is None:
                    with patch.object(heat,'Sources',bank.Source):
                        system=ports.Response(*stack.enter_context(model.circuit(folder,h,mode)))
                out=system.apply(s,record['result'],tag in ports.CONTROL)
                part=label.with_suffix('.part')
                part.write_text(json.dumps(dict(**receipt,response=out),allow_nan=False,sort_keys=True)+'\n')
                part.replace(label)
            data=check(label,receipt,record)
            print('installed_response.py',model.STORE,mode,h,tag,round(data['land_matrix_K_W'][1][1],6),flush=True)
    assert plan.stamp(model)==key


if __name__=='__main__':
    assert __debug__
    model=select(sys.argv[2])
    for spec in sys.argv[3:]:
        if spec=='--check':continue
        a,b,*rest=spec.split(':')
        tags=rest[0].split(',')if rest else ('102-drive-64','102',*[x for x in ports.FIRST if x not in ('102','102-drive-64')])
        series(Path(sys.argv[1])/'board',model,a,float(b),tags,'--check'in sys.argv)
        gc.collect()
