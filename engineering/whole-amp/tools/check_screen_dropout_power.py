"""Test a nonzero screen pass voltage loss in the loaded low-line amplifier."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_screen_clamp_playing import amp, check, read_model, SHA


def case(job, models, xml, bav, guard):
    baseline, drop = job
    mains = baseline['nominal_V']
    ref = baseline['attempts'][-1]['simulation']
    drive = ref['pickup_mVpk']
    prior_drive, prior_power = drive, None
    slope = 3.15
    attempts = []
    for _ in range(4):
        base = (models, xml, f'{mains}_screen_loss_{drop:g}', .9, drive, 0, 128)
        row = check((base,bav,mains,guard,'fitted'),duration=4.8,screen_drop_V=drop)
        if 'simulation' not in row:
            raise RuntimeError(row)
        sim = row['simulation']
        final, prior = sim['final'], sim['prior']
        power = final['fundamental_W']
        attempts.append(dict(input_mVpk=drive, fundamental_W=power, thd_pct=final['thd_pct'],
            prior_power_W=prior['fundamental_W'], prior_thd_pct=prior['thd_pct'],
            raw_screen_V=final['b_screen']['mean'], ht_upper_Arms=final['ht_upper_Arms'],
            upper_screen_W=max(final[k]['screen_W'] for k in 'ab'), deck_sha256=row['deck_sha256']))
        print(mains,drop,attempts[-1],flush=True)
        if abs(25-power) <= .025:
            break
        if prior_power is not None:
            slope = (power-prior_power)/(drive-prior_drive)
            if not .1 < slope < 15:
                break
        prior_drive, prior_power = drive, power
        drive += (25-power)/slope
    last = attempts[-1]
    return dict(selector_V=mains, screen_drop_V=drop, attempts=attempts,
        rated_match=bool(abs(last['fundamental_W']-25)<=.025),
        meets_thd=bool(last['thd_pct']<=5), settled_delta_W=abs(last['fundamental_W']-last['prior_power_W']))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','bav','catch'):
        parser.add_argument(name)
    args = parser.parse_args()
    sim = amp.AMP/'simulation'
    groups = json.loads((sim/'guard-rated-power.json').read_text())['groups']
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs = [(base,drop) for base in groups for drop in (3.,6.)]
        with ProcessPoolExecutor(max_workers=4) as pool:
            rows = list(pool.map(partial(case,models=(args.sic,args.diode),xml=xml,bav=args.bav,
                                         guard=read_model(args.catch)),jobs))
    (sim/'screen-dropout-power.json').write_text(json.dumps(dict(checkpoint='CB-296',hardware_verified=False,
        catch_model_sha256=SHA,ceiling_V=375,target_W=25,match_tolerance_W=.025,thd_limit_pct=5,
        rows=rows),indent=2)+'\n')
