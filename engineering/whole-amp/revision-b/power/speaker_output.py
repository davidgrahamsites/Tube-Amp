"""Report terminal watts only. Keep the earlier 8 ohm fixture meter outside every speaker result."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import argparse
import json
import sys

import loaded_guard
import speaker_level
import zero_charge
from speaker_cases import choose
from speaker_limits import inputs,case


def execute(folder,kind,line):
    ident=inputs()[line]
    task={'loaded':lambda:loaded_guard.run(folder,line,[128,256]),
          'level':lambda:speaker_level.run(folder,line),
          'zero':lambda:zero_charge.run(folder,line)}
    if folder is not None:
        print('speaker_output.py',kind,line,'V',file=sys.stderr,flush=True)
        # The historical shared solver prints V^2/8. Never pass that number through.
        with redirect_stdout(StringIO()):
            task[kind]()
    r=case(kind,line,ident)
    z=r['final']
    return dict(line_V=line,variant=kind,input_mVpk=r['input_mVpk'],steps=[128,256],
                real_W=z['real_W'],fundamental_W=z['fundamental_W'],apparent_VA=z['apparent_VA'],
                V_rms=z['voltage_Vrms'],I_rms=z['current_Arms'],maximum_voltage_THD_pct=r['maximum_voltage_THD_pct'],
                maximum_current_THD_pct=r['maximum_current_THD_pct'],peak_energy_residual_W=r['diagnostics']['energy_residual_W'],
                file=r['file'],release=False,hardware_verified=False)


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('kind',choices=['loaded','level','zero'])
    a.add_argument('line',type=choose)
    a.add_argument('--run',type=Path,help='Only run the solver when a warm circuit folder is supplied.')
    q=a.parse_args()
    print(json.dumps(execute(q.run,q.kind,q.line),allow_nan=False))
