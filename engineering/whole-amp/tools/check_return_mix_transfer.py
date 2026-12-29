"""Measure dry and wet small-signal transfers independently in the CB-196 circuit."""
import argparse
import hashlib
import json
from pathlib import Path

from check_loaded_return_mix import AMP, WET, change, netlist, sp


def sweep(sic, diode, state, source, *, frequencies=(20,82,440,1000,5000,20000)):
    text = netlist(sic,diode,6600,42.26,10,0,state,1000)
    for variant,prefix in [('send_lifted','C601 '),('mix_lifted','R618 ')]:
        if state==variant:
            row,=[line for line in text.splitlines() if line.startswith(prefix)]
            text=change(text,row,'* Only this branch lifted for attribution')
    if source == 'tank':
        text=change(text,'VINPUT pedal 0 dc 0 ac 1 SIN(0 0.04226 1000)',
                    'VINPUT pedal 0 dc 0 ac 0')
        text=change(text,'VTANK tanksrc 0 DC 0 SIN(0 0.01 1000 0 0 0)',
                    'VTANK tanksrc 0 DC 0 AC 1')
    sp.load(text)
    sp.cmd('op')
    rows=[]
    for hz in frequencies:
        sp.cmd(f'ac lin 1 {hz} {hz}')
        nodes=['fx_return','mix_out','speaker']
        if state != 'disconnected':
            nodes += ['driver','drivecap','out_buf','wet_ac','recout']
        phasors={n:complex(sp.vector('v('+n+')')[-1]) for n in nodes}
        if state!='disconnected':
            phasors['coil_A']=(phasors['driver']-phasors['drivecap'])/220
        rows.append(dict(hz=hz, state=state, source=source,
                         responses={n:[v.real,v.imag] for n,v in phasors.items()}))
    sp.cmd('destroy all')
    sp.cmd('remcirc')
    return rows


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic_model')
    parser.add_argument('diode_model')
    args=parser.parse_args()
    rows=[]
    for state in ('disconnected','active','muted','send_lifted','mix_lifted'):
        for source in (('pedal',) if state not in ('active','muted') else ('pedal','tank')):
            rows.extend(sweep(args.sic_model,args.diode_model,state,source))
    paths=[WET,AMP/'three-board-layout/boards/Renegade_Reverb.kicad_pcb',
           Path(__file__).with_name('check_loaded_return_mix.py')]
    out=dict(checkpoint='CB-196',primary_ohm=6600,
             sources={str(p.relative_to(AMP)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
             values='complex [real,imag] per volt of independent AC source',rows=rows)
    (AMP/'simulation/return-mix-transfer.json').write_text(json.dumps(out,indent=1)+'\n')
