"""CB-082. Check a four-film independent cutoff with the present reference tolerances."""
from itertools import product
from math import log
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import low_line_rail as rail
import json
import re
import subprocess

from low_line_cutoff import closed_form
from output_thermal_budget import read, RESULTS
from regulator_bank import EXE


def measure(raw, cap, trip, delay):
    crossing = 855*cap*1e-6*log((raw-310)/(raw-trip))
    interrupt = crossing+delay
    stop = interrupt+.001
    deck = f"""Independent interruption, guard and series pass both bypassed
Vraw raw 0 {raw}
Rfeed raw feed 855
Sopen feed pin command 0 gate
.model gate SW(Ron=.001 Roff=1e10 Vt=.5 Vh=0)
Vcmd command 0 PWL(0 1 {interrupt} 1 {interrupt+.0000002} 0)
Cstorage pin 0 {cap}u IC=310
.tran 0 {stop} 0 1u uic
.meas tran peak MAX V(pin)
.meas tran end_V FIND V(pin) AT={stop}
.end
"""
    with TemporaryDirectory(prefix='renegade-cutoff-') as td:
        path=Path(td)/'cutoff.cir'
        path.write_text(deck)
        subprocess.run([EXE,'-b',str(path)],check=True,capture_output=True,timeout=25)
        logtext=path.with_suffix('.log').read_bytes().decode('utf-16le')
        def number(name):
            line=next(x for x in logtext.splitlines() if x.startswith(name+':'))
            return float(re.search(r'=\s*([-+.\deE]+)',line)[1])
        peak=number('peak')
        number('end_v')
    return dict(raw_V=raw,surviving_uF=cap,trip_V=trip,delay_ms=delay*1000,spice_peak_V=peak,
                analytic_peak_V=closed_form(raw,855,cap*1e-6,delay,start=trip))


if __name__=='__main__':
    corners=[]
    for ref,rt,rb,offset,ib in product((.991,1.009),(.999,1.001),(.999,1.001),
                                       (-.004,.004),(-62.5e-9,62.5e-9)):
        top=4*80500*rt
        corners.append((2.5*ref+offset)*(1+top/(2490*rb))+ib*top)
    lo,hi=min(corners),max(corners)
    counts=read('cutoff-delay-budget')
    rows=[measure(raw,cap,trip,delay) for raw,cap,trip,delay in
          product((440,550),(3*47*.95**2,4*47*.95**2),(lo,hi),(.002,.01))]
    full=next(r for r in counts['faults'] if r['count']==4)['max_storage_J']
    initial=read('local-reservoir')['capacitor_max_energy_J']
    ratio=full/initial
    old=read('output-film-bank')['guarded_step']
    power=read('guarded-repeat-energy')['rows'][-1]
    pack=dict(stored_J=full,duration_above_point4_W_s=max(r['seconds_above_general_mode'] for r in old)*ratio,
              max_initial_part_W=max(r['initial_part_W'] for r in old),
              seconds_for_mean_below_1W=power['seconds_for_mean_below_1W']*ratio,
              minimum_repeat_s_at_point4W=max(r['min_repeat_s_at_general_mean'] for r in old)*ratio)
    prior_bleed=rail.bleed_mA
    def revised_bleed(cfg,v=310.):
        # Remove the former 328k / 2.49k hard-trip divider from the startup load.
        return prior_bleed(cfg,v)+1000*v*(1/(324490*.999)-1/330490)
    with patch.object(rail,'CAP_NOM',4*47*1.05**2/(4*1.2)), \
         patch.object(rail,'VBE_ONSET_HOT',.02673*rail.CAND['sense']*1.01), \
         patch.object(rail,'bleed_mA',revised_bleed):
        starts=[dict(rail.startup(rail.CAND,raw-5.),applied_raw_V=raw) for raw in (340,390,440)]
    result=dict(trip_range_V=[lo,hi],threshold_corners_V=corners,rows=rows,guarded_output=pack,
                starts=starts)
    (RESULTS/'tight-cutoff.json').write_text(json.dumps(result,indent=1)+'\n')
