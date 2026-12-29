"""Test the existing bias trimmer against the hot-copper 25 W low-line failure."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from check_loaded_return_mix import change
from check_output_copper_drive import SIM, STEP, baseline, measure, replay_winding


def run(job,models,xml):
    original,reference,trim=job
    def probe(deck,end,factor,rp,r4,r8):
        deck=change(deck,'Rtrim bias_out bias_min 25000',f'Rtrim bias_out bias_min {trim}')
        drive=reference['attempts'][-1]['drive_mVpk']
        attempts=[]
        for _ in range(5):
            driven,count=re.subn(r'(?m)^(Bsource PICKUP 0 V=)[^*]+',rf'\g<1>{drive/1000}',deck)
            assert count==1
            values=measure(driven,end,STEP,rp,r4,r8,original['params']['screen_feeds_ohm'][0],winding_currents=True)
            now=dict(drive_mVpk=drive,deck_sha256=sha256(driven.encode()).hexdigest(),**values)
            attempts.append(now)
            print(reference['mains_V'],trim,round(drive,5),round(now['power_W'],4),round(now['distortion_pct'],4),flush=True)
            if abs(now['power_W']-25)<.025:
                break
            slope=2.8
            if len(attempts)>1:
                prev=attempts[-2]
                estimate=(now['power_W']-prev['power_W'])/(drive-prev['drive_mVpk'])
                if .3<estimate<15:
                    slope=estimate
            drive+=(25-now['power_W'])/slope
        return dict(trim_ohm=trim,mains_V=reference['mains_V'],attempts=attempts,
                    matched=abs(attempts[-1]['power_W']-25)<.025)
    return replay_winding(original,'hot_copper',models,xml,probe)['trace']


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav','us1m'):
        parser.add_argument(name)
    models=tuple(vars(parser.parse_args()).values())
    source=SIM/'output-copper-drive.json'
    original_rows=json.loads((SIM/'preamp-winding-restart.json').read_text())['rows']
    jobs=[]
    for ref in json.loads(source.read_text())['rows']:
        if ref['mode']!='hot_copper':
            continue
        original,=[r for r in original_rows if r['deck_sha256']==ref['original_CB354_deck_sha256']]
        for trim in ([23000] if ref['mains_V']==108 else [23000,21000]):
            jobs.append((original,ref,trim))
    output=SIM/'hot-bias-margin.json'
    record=dict(checkpoint='CB-366',hardware_verified=False,source_sha256={source.name:sha256(source.read_bytes()).hexdigest()},
                complete=False,rows=[],scope='Same CB-362 hot linear winding and loaded rails, change only the existing '
                                             '25 kΩ bias trimmer setting and rematch guitar input. Low-line screening only.')
    def save():
        temp=output.with_suffix('.partial')
        temp.write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')
        temp.replace(output)
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([baseline.amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(baseline.amp.BOARD)],check=True)
        with ProcessPoolExecutor(max_workers=3) as pool:
            jobs_done=[pool.submit(run,job,models,xml) for job in jobs]
            for future in as_completed(jobs_done):
                record['rows'].append(future.result())
                record['rows'].sort(key=lambda r:(r['mains_V'],r['trim_ohm']))
                record['complete']=len(record['rows'])==len(jobs)
                save()


if __name__=='__main__':
    main()
