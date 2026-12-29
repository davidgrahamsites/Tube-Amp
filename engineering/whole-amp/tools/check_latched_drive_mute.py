"""Test a separate drive mute during the primary-interruption transients of CB-248."""
import argparse
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from check_output_shutdown import amp, evaluate, DELAY


def trial(args):
    job, mute, label = args
    return dict(test=label,mute_command_s=mute,**evaluate(job,mute_s=mute,duration=1.2))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','bav'):
        parser.add_argument(name)
    args=parser.parse_args()
    reference=json.loads((amp.AMP/'simulation/output-shutdown.json').read_text())['open_loop']
    jobs=[]
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        for r in reference:
            if r['case'] not in ('overload','short_B'):
                continue
            for only_tube, welded in [(False,False),(False,True),(True,False)]:
                if only_tube and not r['short_B']:
                    continue
                sense='tube' if only_tube else 'ht'
                trip=r['trace'][sense]['earliest_threshold_crossings_s']['high']
                label=r['case']+'_'+('welded' if welded else 'opened')+'_'+sense
                args1=((args.sic,args.diode),xml,args.bav,label,r['nominal_V'],1.1,r['drive_mVpk'],
                       r['short_B'],None if welded else trip+DELAY)
                jobs.append((args1,trip+.005,label))
        with ProcessPoolExecutor(max_workers=3) as pool:
            rows=list(pool.map(trial,jobs))
    (amp.AMP/'simulation/latched-drive-mute.json').write_text(json.dumps(dict(checkpoint='CB-252',
        mute_delay_s=.005,primary_delay_s=DELAY,cases=rows,hardware_verified=False),indent=1)+'\n')
