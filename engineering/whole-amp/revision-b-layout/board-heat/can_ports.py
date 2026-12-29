"""Build independent C29/C30 responses with the signed board stack and all four feed resistors."""
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
import json,sys,gc
import plug_cases as plan
from plug_cases import read,sha,use,HOLD,ref
from assembly_cases import bank,heat
import review_can_ports as ports

def series(folder,mode,h,tags,verify):
    key=plan.stamp()
    with ExitStack()as stack:
        system=None
        for tag in tags:
            record,_=plan.solve(folder,mode,h,tag,'nominal',key)
            file=plan.path_for(folder,mode,h,tag,'nominal')[0]
            s,event,origin=heat.inputs(folder,tag)
            assert event is None and len(origin)==1
            assert ports.h is heat and len(ports.FIRST)==24 and tag in ports.FIRST
            label=folder/'plug'/('reservoir-'+file.name[5:])
            contract=dict(heat_hash=sha(file),script=sha(Path(__file__)),solver=sha(Path(ports.__file__)),
                signal=tag,mode=mode,step_mm=h,circuit=heat.full(s),source=origin[0].name,source_hash=sha(origin[0]),
                devices={k:s.lands[k]for k in ports.CANS},**HOLD)
            if not verify and not label.exists():
                if system is None:
                    with patch.object(heat,'Sources',bank.Source):
                        system=ports.Response(*stack.enter_context(use.circuit(folder,h,mode)))
                out=system.apply(s,record['result'],tag in ports.CONTROL)
                part=label.with_suffix('.part')
                part.write_text(json.dumps(dict(**contract,response=out),allow_nan=False,sort_keys=True)+'\n')
                part.replace(label)
            saved=read(label)
            assert all(saved[k]==v for k,v in contract.items())
            data=saved['response']
            assert data['start_C'][:2]==[record['result']['land_C'][k]['mean_C']for k in ports.CANS]
            assert data['land_matrix_K_W']==data['response_K_W'][:2] and data['injection_W']==.25
            assert all(r['residual_W']<1.e-8 and abs(r['balance_W'])<1.e-6 for r in data['checks'])
            assert bool(data['direct'])==(tag in ports.CONTROL)
            if data['direct']:assert data['direct']['difference_K']<1.e-5
            print('can_ports.py',mode,h,tag,round(data['land_matrix_K_W'][1][1],6),flush=True)
    assert plan.stamp()==key


if __name__=='__main__':
    assert __debug__
    for spec in sys.argv[2:]:
        if spec=='--check':continue
        a,b,*rest=spec.split(':')
        series(Path(sys.argv[1])/'board',a,float(b),rest[0].split(',')if rest else ('102',*[x for x in ports.FIRST if x!='102']),'--check'in sys.argv)
        gc.collect()
