"""CB-105. Export labeled ngspice controls through the same CSV entry point used for a scope file."""
from math import log
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import json
import subprocess
import sys

from low_line_rail import sp
from output_thermal_budget import RESULTS,read


def simulate(delay_ms,tail_ms,source_loss_ms=None,restore_ms=None,welded=False):
    r=read('feed-interruption-margin')['resistance_range_ohm'][0]
    c=read('interruption-charge')['surviving_F']
    trip=329.983
    start=r*c*log((550-320)/(550-trip))
    slope=1e-8
    knee=start+delay_ms*.001
    end=knee+tail_ms*.001
    pulse=(f'{knee} 1 {knee+slope} .1 {end} .1 {end+slope} 0' if tail_ms
           else f'{knee} 1 {knee+slope} 0')
    source='550'
    duration=end+.001
    if source_loss_ms is not None:
        loss=start+source_loss_ms*.001
        points=f'0 550 {loss} 550 {loss+slope} 300'
        if restore_ms is not None:
            restore=start+restore_ms*.001
            points+=f' {restore} 300 {restore+slope} 550'
        source=f'PWL({points})'
        duration=max(duration,start+.017)
    gain='1' if welded else f'PWL(0 1 {pulse})'
    sp.load(f"""Known interruption waveform
Vraw raw 0 {source}
Vprobe raw input 0
Vcommand gain 0 {gain}
Bfeed input pin I=V(gain)*max(0,V(input,pin)/{r})
Cbank pin 0 {c} IC=320
Roff pin 0 1e12
.end""")
    sp.cmd('save v(raw) v(pin) i(vprobe)')
    sp.cmd(f'tran 2u {duration} 0 2u uic')
    t,raw,pa,amps=[sp.vector(name) for name in ('time','v(raw)','v(pin)','i(vprobe)')]
    assert t[-1]>=duration-1e-9
    with TemporaryDirectory(prefix='renegade-scope-control-') as td:
        f=Path(td)/'control.csv'
        with f.open('w',newline='') as stream:
            writer=csv.writer(stream)
            writer.writerow(('time_s','raw_V','pa_V','feed_A'))
            writer.writerows(zip(t,raw,pa,amps))
        cli=Path(__file__).with_name('cutoff_capture.py')
        proc=subprocess.run([sys.executable,str(cli),str(f),'--origin','simulation','--unit','Cutoff control ngspice',
              '--channel','pa_V','--trip',str(trip),'--trip-error','0','--raw-error','0','--pa-error','0',
              '--current-error','0','--interval-error','0','--off-limit','0.000001','--min-drive','100',
              '--off-dwell','0.00025','--max-gap','0.00000201'],
              check=True,capture_output=True,text=True)
        row=json.loads(proc.stdout)
    sp.cmd('destroy all')
    return dict(full_ms=delay_ms,tail_ms=tail_ms,**row)


if __name__=='__main__':
    rows=[simulate(full,tail) for full,tail in ((2,0),(2,5),(8,5),(10,5))]
    (RESULTS/'cutoff-capture-controls.json').write_text(json.dumps(dict(rows=rows),indent=1)+'\n')
