"""Replay a normalled clean-channel overload waveform through the compact PA340 circuit."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from check_return_swing_budget import AMP, BOARD, build, channel_section, loop, sp
import check_pa_tracking_clamp as tracking

HZ = 5000
POINTS = 256


def acquire(args, xml):
    deck = channel_section(build([args.sic,args.diode,xml,'clean',1000,1,HZ,96]))
    sp.load(deck)
    sp.cmd('op')
    sp.cmd('save v(jack_tip) v(low)')
    sp.cmd('tran 2.083333333u .16 .157 2.083333333u')
    t = np.asarray(sp.vector('time'))
    if not len(t) or t[-1]<.16-1e-10:
        raise RuntimeError('Incomplete native source wave')
    grid = .16 + (np.arange(POINTS)/POINTS-1)/HZ
    tip = np.interp(grid,t,sp.vector('v(jack_tip)'))
    low = np.interp(grid,t,sp.vector('v(low)'))
    # Start the repeated waveform at its zero crossing, preserving its phase internally.
    index = np.argmin(abs(tip))
    return dict(hz=HZ,samples_per_period=POINTS,tip_V=np.roll(tip,-index).tolist(),
                low_V=np.roll(low,-index).tolist(),source_deck_sha256=sha256(deck.encode()).hexdigest())


def replay(job):
    models, sample_file, rail, corner, scale, steps = job
    data = json.loads(Path(sample_file).read_text())
    signal = np.asarray(data['tip_V'])
    pa = tracking.pa
    deck = pa.build((*models,True,2,'both',rail,HZ))
    deck = tracking.feedback(deck,10,corner,12.5*(1+.1*corner),267,.02515)
    cycles = 32
    trace = []
    for cycle in range(cycles):
        start = cycle/HZ
        for i,v in enumerate(signal):
            when = start+i/(POINTS*HZ)
            trace.append(f'{when:.12g} {scale*v*min(when*HZ/2,1):.10g}')
    trace.append(f'{cycles/HZ:.12g} {scale*signal[0]:.10g}')
    pwl = '\n'.join('+ '+' '.join(trace[i:i+8]) for i in range(0,len(trace),8))
    deck = pa.replace_line(deck,f'VINPUT input6 0 dc 0 ac 1 SIN(0 1.35 {HZ})',
                          'VINPUT input6 0 PWL(\n'+pwl+'\n+ )')
    deck = deck.replace('.options method=trap maxord=2','.options method=gear maxord=2')
    sp.load(deck)
    sp.cmd('save v(preout) v(low) v(fx_return)')
    dt = 1/(steps*HZ)
    sp.cmd(f'tran {dt} {cycles/HZ} {(cycles-4)/HZ} {dt}')
    t = np.asarray(sp.vector('time'))
    if not len(t) or t[-1]<cycles/HZ-1e-10:
        raise RuntimeError(str(sp.logs[-3:]))
    sample = (cycles-1+np.arange(POINTS)/POINTS)/HZ
    waves = {}
    drift = {}
    for name in ('preout','low','fx_return'):
        v = sp.vector('v('+name+')')
        now = np.interp(sample,t,v)
        old = np.interp(sample-1/HZ,t,v)
        waves[name] = now.tolist()
        drift[name] = float(max(abs(now-old)))
    return dict(rail_V=rail,corner=corner,scale=scale,steps=steps,wave_V=waves,
                last_cycle_drift_V=drift,deck_sha256=sha256(deck.encode()).hexdigest())


def child(job):
    run = subprocess.run([sys.executable,__file__,'--worker',json.dumps(job)],text=True,
                         capture_output=True,timeout=1200)
    if run.returncode:
        return dict(rail_V=job[2],corner=job[3],scale=job[4],steps=job[5],unresolved=run.stderr[-450:])
    return json.loads(run.stdout.splitlines()[-1])


if __name__=='__main__':
    if sys.argv[1:2]==['--worker']:
        print(json.dumps(replay(json.loads(sys.argv[2])),allow_nan=False))
    else:
        parser=argparse.ArgumentParser(description=__doc__)
        for name in ('sic','diode','bav'):
            parser.add_argument(name)
        args=parser.parse_args()
        with TemporaryDirectory() as tmp:
            xml=Path(tmp)/'main.xml'
            subprocess.run([loop.CLI,'sch','export','netlist','--format','kicadxml','-o',str(xml),str(BOARD)],check=True)
            source=acquire(args,str(xml))
            path=Path(tmp)/'source.json'
            path.write_text(json.dumps(source))
            jobs=[[list((args.sic,args.diode,args.bav)),str(path),rail,corner,scale,steps]
                  for rail,steps in ((300,384),(320,384),(300,768))
                  for corner in (-1,1) for scale in (.1,1)]
            with ThreadPoolExecutor(max_workers=3) as pool:
                rows=list(pool.map(child,jobs))
        summaries=[]
        for high in rows:
            if high['scale']!=1 or 'unresolved' in high:
                continue
            small, = [r for r in rows if r['scale']==.1 and
                      all(high[k]==r[k] for k in ('rail_V','corner','steps'))]
            if 'unresolved' in small:
                continue
            record={k:high[k] for k in ('rail_V','corner','steps')}
            for name,wave in high['wave_V'].items():
                full=np.array(wave)
                ref=np.array(small['wave_V'][name])
                delta=full-full.mean()-10*(ref-ref.mean())
                record[name]=dict(min_V=min(full),max_V=max(full),
                                  peak_shape_error_V=max(abs(delta)),
                                  relative_rms_shape_error=float(np.std(delta)/(10*np.std(ref))))
            summaries.append(record)
        output=dict(checkpoint='CB-217',source=source,rows=rows,comparisons=summaries,hardware_verified=False)
        (AMP/'simulation/return-overload-replay.json').write_text(json.dumps(output,indent=1)+'\n')
