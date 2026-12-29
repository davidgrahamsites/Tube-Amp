"""Apply the candidate conductance envelope to a full cold-start test."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys
from unittest.mock import patch
import startup
import preamp_switch as curve
import models as m


def one(args):
    job, model = args
    original = startup.modify
    def circuit(net, j):
        deck=original(net,j)
        deck=m.replace_card(deck,'Vcmd','Vcmd cutcmd 0 PWL(0 0 7 0 7.002 1)')
        return curve.ramp(deck)
    with patch.object(startup,'modify',circuit):
        row=startup.run(job,model)
    row['conductance_ramp_s']=curve.STEP_S
    print(job, row['regulator']['peak_abs_A'], row.get('pre_end_V'),row['charge_screen'],flush=True)
    return row


def main(model):
    jobs=[dict(line=v,end=14.,step=50e-6) for v in m.LINES]
    jobs.extend([dict(line=132,late=.05,end=7.12,step=20e-6),dict(line=132,late=12.,end=7.12,step=20e-6),
                 dict(line=235.4,late=.050,stray=2.,end=7.12,step=20e-6),
                 dict(line=235.4,end=14.,step=25e-6)])
    with ProcessPoolExecutor(2) as pool:
        rows=list(pool.map(one,[(j,model) for j in jobs]))
    record=dict(method='Same complete circuit and controls as startup.py. Switch conductance rises over 2 ms. The trial does not change the fast off requirement.', rows=rows,
                sources={p.name:m.sha256(p.read_bytes()).hexdigest() for p in [model,Path(__file__),Path(m.__file__),Path(curve.__file__),Path(startup.__file__)]},
                hardware_verified=False)
    assert len(rows)==11 and all(r['charge_screen'] and r['limits_met'] and
        r['source_over_100mA_s']==0 and r['regulator']['peak_abs_A']<.1 for r in rows)
    assert all(abs(r['pre_end_V']-267.11)<.02 for r in rows if r['case']['end']==14)
    assert 478.8<max(r['bank_peak_V'] for r in rows)<479.1
    (m.OUT/'ramped-start.json').write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]))
