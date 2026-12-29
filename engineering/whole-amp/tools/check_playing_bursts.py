"""Compare a fast winding trip and a time-weighted winding trip on specified guitar-input bursts."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from check_output_shutdown import amp, evaluate, rolling, STEP, WATCH


def test(job, *, cycle_matched=False, open_rectifier=None):
    base, width, period, count = job
    start=.4
    end=max(1.35,start+(count-1)*period+width+.25)
    def input_envelope(deck):
        nodes=[(0.,0.)]
        for i in range(count):
            a=start+i*period
            nodes.extend([(a,0.),(a+.005,1.),(a+width-.005,1.),(a+width,0.)])
        source='Vstrum envelope 0 PWL('+' '.join(f'{t:.8f} {v}' for t,v in nodes)+')\n'
        old='min(1,max(0,(time-0.6)/.1))'
        assert deck.count(old)==1
        if open_rectifier:
            ref, cathode = ('D3','hv_a da') if open_rectifier=='upper' else ('D5','hv_b db')
            text = f'{ref} {cathode} hvrect'
            assert deck.count(text)==1
            deck=deck.replace(text,'Rdiode_open '+cathode+' 1G')
        return deck.replace(old,'V(envelope)').replace('.end\n',source+'.end\n')
    def capture(deck,stop):
        sp=amp.sp
        sp.load(deck)
        sp.cmd('option itl4=300')
        sp.cmd('save '+' '.join(WATCH))
        sp.cmd(f'tran {STEP} {stop} 0 {STEP}')
        t=np.asarray(sp.vector('time'))
        if not len(t) or t[-1]<stop-1e-8:
            raise ValueError(f'Trace stopped at {t[-1] if len(t) else 0}')
        grid=np.arange(round(stop/STEP)+1)*STEP
        waves=[np.interp(grid,t,sp.vector(n)) for n in WATCH]
        sp.cmd('destroy all')
        assert np.isfinite(waves).all()
        n=round(.1/STEP)
        period_s = 1/(60 if base[4]==120 else 50) if cycle_matched else .02
        nfast=round(period_s/STEP)
        def rms(wave,length):
            return np.sqrt(np.maximum(0.,rolling(wave**2,length)))
        fast=np.maximum.reduce([rms(a,n) for a in waves[:3]])
        severe=np.maximum.reduce([rms(a,nfast) for a in waves[:3]])
        decay=np.exp(-STEP/1.)
        # Charge the thermal proxy initially to idle, using an actual quiet
        # 100 ms of the warm trace; enable at the end of this quiet interval.
        begin=round(.30/STEP)
        heat=[]
        for a in waves[:3]:
            initial=float(np.mean(a[begin-n:begin]**2))
            power = a[begin:]**2
            mean = np.empty_like(power)
            previous = initial
            for index, value in enumerate(power):
                previous += (1-decay)*(value-previous)
                mean[index] = previous
            heat.append(np.sqrt(np.maximum(0.,mean)))
        slow=np.maximum.reduce(heat)
        def metric(sig,ts,trip):
            active=ts>=start
            seq=np.flatnonzero(active & (sig>=trip))
            return dict(peak_A=float(max(sig[active])),trip_s=float(ts[seq[0]]) if len(seq) else None)
        if cycle_matched:
            rows = []
            for factor in (.95,1.05):
                # A rectifier may already be open during idle. Inspect the
                # whole valid interval for the fast path, including pre-drive.
                fast_indices=np.flatnonzero(severe>=.450*factor)
                slow_indices=np.flatnonzero(slow>=.260*factor)
                fast_trip=float(grid[nfast-1:][fast_indices[0]]) if len(fast_indices) else None
                slow_trip=float(grid[begin:][slow_indices[0]]) if len(slow_indices) else None
                rows.append(dict(factor=factor,fast_trip_s=fast_trip,slow_trip_s=slow_trip))
            return dict(fast_window_s=nfast*STEP,fast_peak_A=float(max(severe)),slow_peak_A=float(max(slow)),
                        thresholds=rows)
        return dict(original_100ms=metric(fast,grid[n-1:],.260*.95),
                    thermal_1s=metric(slow,grid[begin:],.260*.95),
                    severe_20ms=metric(severe,grid[nfast-1:],.450*.95),
                    tube_100ms_peak_A=float(max(np.max(rolling(w,n)) for w in waves[3:])))
    row=evaluate(base,duration=end,extra_network=input_envelope,probe=capture)
    return dict(width_s=width,period_s=period,pulses=count,**row)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ('sic','diode','bav'):
        parser.add_argument(n)
    args=parser.parse_args()
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        cases=[(.015,1.,1),(.050,1.,1),(.200,1.,1),(.100,.200,6),(1.2,2.,1)]
        jobs=[(((args.sic,args.diode),xml,args.bav,f'burst_{w}_{n}',120,1.1,100.,False,None),w,t,n)
              for w,t,n in cases]
        with ProcessPoolExecutor(max_workers=3) as pool:
            rows=list(pool.map(test,jobs))
    (amp.AMP/'simulation/playing-bursts.json').write_text(json.dumps(dict(checkpoint='CB-255',tone_Hz=1000,
        waveform='100 mV peak into clean channel, 5 ms ramps, warm high line, direct winding truth',
        hardware_verified=False,rows=rows),indent=1)+'\n')
