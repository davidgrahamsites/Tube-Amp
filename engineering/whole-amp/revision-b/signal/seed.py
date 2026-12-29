"""Seed DC convergence from the independent 15 V wet-cell settling runs. Reject false roots."""
import json
from pathlib import Path
import sys
from functools import lru_cache
import numpy as np
from unittest.mock import patch
import wet as fixture
from wet import cal
from hashlib import sha256

DATA=[v['final'] for v in cal.PREV_BIAS if v['name'].startswith('15-')]
REFS=fixture.read('panel-wet-commands')['rows']
ORIG=cal.ac_cell


def guess(v):
    return {n:float(np.interp(v,[x['target'] for x in DATA],[x[n] for x in DATA]))
              for n in ('out','bo','be','bbas','abc','db','acin','plus','minus')}


def seeded(total,v,style='direct'):
    sp=cal.base.sp
    old=sp.cmd
    load=sp.load
    seeds=guess(v)
    records=[]
    def setup(d):
        line,=[x for x in d.splitlines() if x.startswith('.nodeset ')]
        nodes='.nodeset v(io)=0 '+' '.join(f'v({n})={x:.13g}' for n,x in seeds.items())
        return load(d if style=='intermediate' else d.replace(line,nodes))
    def cmd(command):
        if command.startswith('optran'):
            old('option method=gear maxord=2 reltol=.0001 vntol=1e-7 abstol=1e-12 itl1=110 itl4=400')
            if style=='intermediate':
                return old('optran 0 0 0 100n 200u 0')
            if style=='direct':
                return old('optran 1 1 1 100n 0 0')
            return old('optran 0 0 0 1u 300u 0')
        ans=old(command)
        if command=='op':
            row={n:sp.vector('v('+n+')')[-1] for n in seeds}
            records.append(row)
            assert abs(row['out'])<.006 and abs(row['be']-v)<.002,row
        return ans
    with patch.object(sp,'load',setup),patch.object(sp,'cmd',cmd):
        m,dc=ORIG(total,v)
    assert len(records)==2 and max(abs(a-records[1][n]) for n,a in records[0].items())<5e-5
    assert 0<=abs(m[cal.IDX,1,0])<1.2
    return m,dc


@lru_cache(None)
def calibrated(total,v):
    style='direct' if v<=2.5 else ('intermediate' if v<4.995 else 'damped')
    return seeded(total,v,style)


if __name__=='__main__':
    cal.base.FREQ=cal.FREQ
    record=[]
    for v in [0,.005,1.25,2.5,3.75,4.995,5]:
        matrix,dc=calibrated(224468.66,v)
        expected=next((x for x in REFS if x['target_V']==v and x['cell_temp_C']==27 and x['Vref']==5),None)
        error=None
        if expected:
            error=dc['out']-expected['wet_out_DC_V']
            assert abs(error)<.0001,(v,error)
        print('check',v,dc['out'],error,flush=True)
        record.append(dict(target_V=v,buffer_V=dc['out'],dc_error_to_CB473_V=error,
                    one_kHz=float(abs(matrix[cal.IDX,1,0]))))
    # Strong nonphysical DC values appeared when a transient seed was reused without checking the cell.
    # Verify the settled buffer and transistor voltages before accepting either matrix column.
    solver=Path(__file__)
    with patch.object(cal,'ac_cell',calibrated):
        fixture.main(Path(sys.argv[1]))
    f=fixture.rm.m.OUT/'wet-verified.json'
    data=json.loads(f.read_text())
    data.update(solver_checks=record,conditioning='Controlled DC solve for 0 to 2.5 V. Enter 3.75 V with the original bias nodes and a 200 us settling step. Use the four CB473 state estimates and 300 us settling at the two near-dry commands. Reject unphysical DC roots. Compare five buffer voltages independently at the 224468.66 ohm reference.',solver_sha256=sha256(solver.read_bytes()).hexdigest())
    f.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
