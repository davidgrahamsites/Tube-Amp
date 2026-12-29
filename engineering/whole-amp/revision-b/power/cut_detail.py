"""Repeat four cutoff edges with 0.25 us breakpoints on the existing straight line.
Keep the same 100 uA maximum current residual at any recorded point.
"""
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
import json
import sys

import cut_trip as coarse


def run(folder):
    original=coarse.op.primary
    def refine(d,fault,when,*args):
        d=original(d,fault,when,*args)
        old=next(line for line in d.splitlines() if line.startswith('Vcuttrip '))
        expected=f'Vcuttrip cut_ok 0 PWL(0 1 {when+.00014} 1 {when+.00015} 0)'
        assert old==expected and d.count('.options reltol=0.001')==1
        extra=' '.join(f'{when+.00014+i*.25e-6:.10f} {1-i/40:.6f}' for i in range(41))
        d=d.replace(old,'Vcuttrip cut_ok 0 PWL(0 1 '+extra+')')
        return d.replace('.options reltol=0.001','.options reltol=0.0005')
    with patch.object(coarse.op,'primary',refine):
        rows=[coarse.one(folder,c) for c in ((8.,True,True,17.5),(0.,True,True,25.),
              (8.,True,True,30.),(0.,False,True,25.),(0.,True,False,30.))]
    files=[Path(m.__file__) for m in (coarse,coarse.op,coarse.f,coarse.pulse)]+[Path(__file__),folder/'us1m']
    doc=dict(hardware_verified=False,release=False,events=rows,relative_tolerance=.0005,
        scope='Same voltage slope over 10 us with extra interpolation knots every 250 ns. Check the accepted time points against the same switch equation. Do not infer time resolution solely from control-card spacing.',
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in files})
    (coarse.m.OUT/'cut-detail.json').write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
