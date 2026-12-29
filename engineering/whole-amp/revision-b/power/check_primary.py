"""Check the small-signal closed/open conductance and the complete release curve in this simulator."""
import math
from pathlib import Path
import json
import numpy as np
import opening as op

BAD='Bprimary line contact I=V(line,contact)*1e-9*exp(27.63102111592855*V(permit)^2*(3-2*V(permit)))'


def fixture(s):
    # Force one volt directly across the contact. Keep the load out of the result.
    d=f"""Primary path regression
Vline line 0 1
Vload contact 0 0
Vperm permit 0 PWL(0 1 10u 1 110u 0 120u 0)
{s}
.options abstol=1e-15 reltol=0.000001
.end
"""
    t,w=op.bias.hold.traces(d,.00012,1.e-7,('line','contact','permit'))
    g=-w['primary_A']/(w['line']-w['contact'])
    a=w['permit']
    assert np.isfinite(g).all() and min(g)>0
    expected=10.**(-9+12*(a*a*(3-2*a)))
    peak=float(np.max(np.abs(g/expected-1)))
    return dict(samples=int(t.size),closed_S=float(g[0]),open_S=float(g[-1]),
                closed_ohm=float(1/g[0]),open_ohm=float(1/g[-1]),max_relative_error=peak)


def check():
    old=fixture(BAD)
    new=fixture(op.CONTACT)
    assert new['max_relative_error']<1.e-6 and new['samples']>1000
    for actual,want in ((new['closed_S'],1000.),(new['open_S'],1.e-9)):
        assert math.isclose(actual,want,rel_tol=1e-6)
    return dict(hardware_verified=False,test='One volt, 100 us permit fall, both endpoints. Compare actual solver response with signed current and base-10 conductance.',
                rejected=old,corrected=new,original_faults_usable=False,
                corrected_source=op.CONTACT)


if __name__=='__main__':
    result=check()
    print(result,flush=True)
    out=Path(__file__).resolve().parents[1]/'evidence'/'contact-model.json'
    out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
