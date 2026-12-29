"""Match 25 W with both cabinet-mount screen-feed resistors at independent tolerance endpoints."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_loaded_screen_supply import SIM, amp, audio_case, read_model, with_terminal_supply
from check_screen_resistor_parts import FACTORS


def solve(job,models,xml,diode):
    selector,drive,feed_a,feed_b=job
    def attach(deck):
        deck=with_terminal_supply(deck,diode,6)
        for label,side,value in (('R41','A',feed_a),('R42','B',feed_b)):
            prefix=f'{label} screen_limited EL34_S{side} '
            assert deck.count(prefix+'1800\n')==1
            deck=deck.replace(prefix+'1800\n',prefix+f'{value:g}\n')
        return deck
    row=audio_case((selector,.9,drive),models,xml,diode,screen_resistance=1800,fixture=attach)
    # The common audio extractor divides each measured voltage-square by the
    # nominal feed. Convert that single derived quantity to the fitted values.
    for attempt in row['attempts']:
        for window in ('prior','final'):
            if window in attempt:
                x=attempt[window]
                x['screen_resistor_W']=[p*1800/r for p,r in zip(x['screen_resistor_W'],(feed_a,feed_b))]
    row.update(feed_A_ohm=feed_a,feed_B_ohm=feed_b)
    return row


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav','us1m'):
        parser.add_argument(name)
    args=parser.parse_args()
    ref=json.loads((SIM/'screen-feed-recovery.json').read_text())['rows']
    jobs=[]
    for r in ref:
        if r['line']<1:
            for a,b in product(FACTORS,repeat=2):
                jobs.append((r['selector_V'],r['attempts'][-1]['input_mVpk'],round(1800*a),round(1800*b)))
    with TemporaryDirectory() as tmp,ProcessPoolExecutor(max_workers=4) as pool:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        run=partial(solve,models=(args.sic,args.us1g,args.bav),xml=xml,diode=read_model(args.us1m))
        results=list(pool.map(run,jobs))
    (SIM/'screen-feed-tolerance.json').write_text(json.dumps(dict(checkpoint='CB-318',hardware_verified=False,
        target_W=25,match_tolerance_W=.025,thd_limit_pct=5,rows=results),indent=1,allow_nan=False)+'\n')
