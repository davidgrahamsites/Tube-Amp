"""Match speaker power with the US1M fitted at both low mains voltages."""
import argparse
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from check_screen_clamp_playing import amp, check, read_model, SHA


def match(job):
    baseline, models, xml, bav, model = job
    previous = baseline['simulation']
    mains = previous['mains_V']
    drive = previous['pickup_mVpk']
    power = previous['final']['fundamental_W']
    slope = 3.15
    attempts = []
    for attempt in range(3):
        stimulus = drive + (25-power)/slope
        base = (models, xml, f'{mains}_guard_match_{attempt+1}', .9, stimulus, 0, 128)
        row = check((base,bav,mains,model,'fitted'),duration=4.8)
        attempts.append(row)
        if 'simulation' not in row:
            break
        final = row['simulation']['final']
        error = final['fundamental_W'] - 25
        if abs(error) <= .025:
            break
        slope = (final['fundamental_W']-power)/(stimulus-drive)
        if not .1<slope<15:
            break
        drive, power = stimulus, final['fundamental_W']
    return dict(nominal_V=mains,baseline=baseline['case'],attempts=attempts)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','bav','catch'):
        parser.add_argument(name)
    args=parser.parse_args()
    sim=amp.AMP/'simulation'
    baseline=json.loads((sim/'screen-clamp-playing.json').read_text())['rows']
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        model=read_model(args.catch)
        jobs=[(r,(args.sic,args.diode),xml,args.bav,model) for r in baseline
              if r['guard']=='fitted' and r['simulation']['line_fraction']==.9]
        assert len(jobs)==2
        with ProcessPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(match,jobs))
    (sim/'guard-rated-power.json').write_text(json.dumps(dict(checkpoint='CB-263',target_W=25,tolerance_W=.025,
        thd_limit_pct=5,model_sha256=SHA,groups=results,hardware_verified=False),indent=1)+'\n')
