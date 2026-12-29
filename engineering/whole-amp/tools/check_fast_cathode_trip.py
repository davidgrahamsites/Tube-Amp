"""Exercise a separate analog tube trip and retry the mixer shunt with finite closure."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from check_output_shutdown import amp, evaluate, STEP, DELAY


def limits(top=17400.):
    # REF3125 0.2% initial error; allocate another 0.1% for temperature.
    # Use 0.1% divider parts and 1% cathode shunts. LM393B non-DGK package:
    # 4 mV offset and 50 nA bias over -40 to +85 C at the stated supply.
    bottom = 1000.
    offset = .004 + 50e-9*(10000*1.01 + top*bottom/(top+bottom))
    def end(sign):
        rt, rb = top*(1-sign*.001), bottom*(1+sign*.001)
        v = 2.5*(1+sign*.003)*rb/(rb+rt)
        return (v+sign*offset)/(1-sign*.01)
    return end(-1), end(1)


def test(args):
    job, hz, tau, threshold, check_only = args
    def network(deck):
        if hz!=1000:
            old='sin(6283.185307179586*time)'
            assert deck.count(old)==1
            deck=deck.replace(old,f'sin({2*np.pi*hz}*time)')
        records = ''.join(f'Rfilter_{s} sense_{s} favg_{s} 10k\nCfilter_{s} favg_{s} 0 {tau/10000}\n'
                          for s in 'ab')
        return deck.replace('.end\n',records+'.end\n')
    def detect(deck,end):
        sp=amp.sp
        sp.load(deck)
        sp.cmd('option itl4=300')
        sp.cmd('save v(favg_a) v(favg_b)')
        sp.cmd(f'tran {STEP} {end} 0 {STEP}')
        t=np.asarray(sp.vector('time'))
        if not len(t) or t[-1]<end-1e-8:
            raise ValueError(f'Detector trace stopped at {t[-1] if len(t) else 0}')
        volts=np.maximum(sp.vector('v(favg_a)'),sp.vector('v(favg_b)'))
        assert np.isfinite(volts).all()
        crossings=np.flatnonzero(volts>=threshold)
        out=dict(crossing_s=float(t[crossings[0]]) if len(crossings) else None,max_V=float(max(volts)))
        sp.cmd('destroy all')
        return out
    result=evaluate(job,duration=1.,extra_network=network,probe=detect)
    crossing=result.get('trace',{}).get('crossing_s')
    row=dict(case=job[3],frequency_Hz=hz,tau_s=tau,comparison_V=threshold,detection=result)
    if crossing is not None and not check_only:
        row['protected']=evaluate((*job[:-1],crossing+DELAY),duration=1.2,extra_network=network,
                                  mute_s=crossing+.005,mute_rise_s=50e-6)
    return row


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','bav'):
        parser.add_argument(name)
    args=parser.parse_args()
    early,late=limits()
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        def base(case,mains,line,mv,short):
            return ((args.sic,args.diode),xml,args.bav,case,mains,line,mv,short,None)
        jobs=[(base('rated_1k',120,.9,8.81535,False),1000,.022*.891,early,True),
              (base('healthy_82Hz_overdrive',120,1.1,100.,False),82.4,.022*.891,early,True),
              (base('short_1k',220,1.1,1000.,True),1000,.022*1.111,late,False),
              (base('short_82Hz',220,1.1,1000.,True),82.4,.022*1.111,late,False)]
        with ProcessPoolExecutor(max_workers=3) as pool:
            rows=list(pool.map(test,jobs))
        prev=json.loads((amp.AMP/'simulation/output-shutdown.json').read_text())['open_loop']
        stimulus=next(r for r in prev if r['case']=='overload')
        at=stimulus['trace']['ht']['earliest_threshold_crossings_s']['high']
        b=base('retry_overload',120,1.1,100.,False)
        retry=evaluate((*b[:-1],at+DELAY),duration=1.2,mute_s=at+.005,mute_rise_s=50e-6)
    (amp.AMP/'simulation/fast-cathode-trip.json').write_text(json.dumps(dict(checkpoint='CB-253',
        equivalent_threshold_A=[early,late],nominal_RC_s=.022,rows=rows,cb252_retry=retry,hardware_verified=False),indent=1)+'\n')
