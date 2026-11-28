"""CB-075. Test the full 0.18–0.22 ohm damping allowance on both fault fixtures."""
from concurrent.futures import ThreadPoolExecutor
import json
import sys
from unittest.mock import patch

import four_resistor_receiver as four
from centered_gain import PAIR,PARTS
from output_thermal_budget import read,RESULTS
from quiet_damping import run as quiet_run
from quiet_solver_agreement import capture
from winding_centering import specification,original,receiver


def regulators(sic,diode,model):
    spec=specification(PAIR)
    source=four.signal
    engine=four.simulate
    def solve(case,model):
        diagnostics=[]
        for option in ('','.options method=gear','.options method=gear reltol=.0005 gmin=3e-12',
                       '.options method=trap reltol=.0015 gmin=1e-11'):
            *settings,net=case
            if option:
                net=net.rsplit('.end',1)[0]+option+'\n.end\n'
            try:
                row=engine((*settings,net),model=model)
                return dict(row,solver_option=option,prior_attempts=diagnostics)
            except RuntimeError as error:
                diagnostics.append(dict(option=option,error=str(error)[-550:]))
        return dict(mode=settings[0],temp_C=settings[1],cap_pF=settings[2],sign=settings[3],
                    phase_deg=settings[4],passed=False,completed=False,prior_attempts=diagnostics)
    rows=[]
    for added in (.18,.22):
        def with_bank(*args,**kwargs):
            net=source(*args,**kwargs)
            for name,value in [('Rbulk19',.018),('Rlocal19',.00375)]:
                net=receiver.component(net,name,value+added)
            return net
        with patch.object(original,'SPEC',spec),patch.object(receiver,'COILS',tuple(x['L'] for x in spec['coils'])), \
             patch.object(four,'CAPS',(*PARTS[:3],680)),patch.object(four,'signal',with_bank),patch.object(four,'simulate',solve):
            rows.extend(dict(row,added_bank_ohm=added) for row in four.faults(sic,diode,model))
    return rows


def quiet(sic,diode):
    jobs=[]
    for row in read('winding-witness-395-825')['quiet']:
        data=(row['shorted'],'quiet',row['source_sign'],None,30,row['coupling'],1)
        spec=(sic,diode,'charged',row['forced_temp_C'],row['terminal_pF'],row['bleed_kohm'],data)
        net=capture(spec,row)
        jobs.extend((net,row,.1,added) for added in (.18,.22))
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(quiet_run,jobs))


if __name__=='__main__':
    args=sys.argv[1:]
    mode='quiet' if len(args)==2 else 'regulator'
    rows=quiet(*args) if mode=='quiet' else regulators(*args)
    (RESULTS/f'qualified-damping-{mode}.json').write_text(json.dumps(dict(rows=rows),indent=1,default=float)+'\n')
