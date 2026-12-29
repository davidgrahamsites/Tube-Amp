"""Retry the split heater at driven conditions from a consistent warm state."""
import argparse
import json
import re
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from check_split_heater_envelope import amp, probe, transform


def drive_case(job, *, consistent_ic=True, ramp=True, stop=1.6):
    inputs, steps = job
    level = inputs[-1]

    def warm_deck(deck):
        deck = transform(deck, True)
        initial_values = [('b_pre',267.11), ('b_early',237.11), ('href',133.555)]
        for node, initial in (initial_values if consistent_ic else []):
            deck, count = re.subn(rf'(?i)(?<=v\({node}\)=)[^ \n]+', str(initial), deck)
            assert count == 1, node
        # Establish idle for 40 ms, then raise the input over 100 ms.
        # The last 1.46 seconds have the same drive as the original run.
        if not ramp:
            return deck
        source = f'VSOURCE PICKUP 0 DC 0 AC 1 SIN(0 {level/1000} 1000)'
        assert deck.count(source + '\n') == 1
        return deck.replace(source, f'Bsource PICKUP 0 V={level/1000}*min(1,max(0,(time-.04)/.1))*sin(6283.185307179586*time)')

    row = probe(inputs, transform=warm_deck, steps=steps, stop=stop)
    if 'nodes' in row:
        row['split_worst_hk_V'] = {
            tube: values['grounded_ct_max_hk_V' if tube in ('k_a','k_b') else 'native_max_hk_V']
            for tube, values in row['nodes'].items()}
    return row


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic')
    parser.add_argument('diode')
    args = parser.parse_args()
    cases = [('high_drive_20',2,1.1,20,192), ('high_drive_200',2,1.1,200,192),
             ('high_drive_20_fine',2,1.1,20,256), ('nom_drive_control',2,1.,.63,192)]
    with TemporaryDirectory() as directory:
        xml = str(Path(directory) / 'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        jobs = [(((args.sic,args.diode),xml,name,index,line,level),steps)
                for name,index,line,level,steps in cases]
        with ProcessPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(drive_case,jobs))
    path = amp.AMP / 'simulation/split-heater-drive.json'
    path.write_text(json.dumps(dict(checkpoint='CB-232',warm_idle_s=.04,ramp_s=.1,rows=results,
                                    hardware_verified=False),indent=1)+'\n')
