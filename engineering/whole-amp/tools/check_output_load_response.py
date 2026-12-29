"""Check the low-frequency load interaction around the actual warm idle point."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_speaker_resonance_load import (SIM, SP, RE, RM, LM, CM, MEASUREMENTS, baseline,
                                          replay_winding, set_magnetics, terminal_load)


def downstream(deck, rails):
    lines=deck.splitlines()
    def position(prefix):
        idx,=[i for i,line in enumerate(lines) if line.startswith(prefix+' ')]
        return idx
    pieces=lines[:position('Bsource')]+lines[position('R24'):position('RK1A')]+lines[position('RPA'):position('Cloop_901')]
    for i,(node,value) in enumerate(rails.items()):
        pieces.append(f'Vdc{i} {node} 0 {value:.12g}')
    return '\n'.join([*pieces,'Vdry FX_RETURN 0 DC 0 AC 1','Vwet OUT_BUF 0 0','.end',''])


def small_signal(base, rails, params, load):
    deck=set_magnetics(terminal_load(downstream(base,rails),load),params)
    SP.load(deck)
    SP.cmd('op')
    plates=[]
    for side in 'ab':
        plate_drop=SP.vector('v(p'+side+'_w)')[-1]-SP.vector('v(ot_p'+side+')')[-1]
        plates.append(plate_drop/73.25)
    points=[]
    for hz in (55.,65.4,82.4,85.,94.,110.,125.,147.,175.,200.):
        SP.cmd(f'ac lin 1 {hz} {hz}')
        assert abs(complex(SP.vector('frequency')[-1]).real-hz)<1e-6
        speaker=complex(SP.vector('v(speaker)')[-1])
        tap=complex(SP.vector('v(ot_4)')[-1])
        current=complex(SP.vector('i(vload_sense)')[-1])
        impedance=speaker/current
        jw=2j*math.pi*hz
        expected=8. if load=='resistor' else RE+1/(1/RM+1/(jw*LM)+jw*CM)
        assert abs(impedance-expected)<1e-6
        points.append(dict(hz=hz,impedance_ohm=[impedance.real,impedance.imag],speaker_V_per_V=abs(speaker),
                           tap4_V_per_V=abs(tap),load_A_per_V=abs(current),
                           real_W_per_Vpk_squared=.5*(speaker*current.conjugate()).real))
    SP.cmd('destroy all')
    SP.cmd('remcirc')
    return dict(deck_sha256=sha256(deck.encode()).hexdigest(),load=load,plate_idle_A=plates,points=points)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav','us1m'):
        parser.add_argument(name)
    models=tuple(vars(parser.parse_args()).values())
    names=('output-tap-interface.json','preamp-winding-restart.json','output-low-line-idle.json','rated-loop-levels.json')
    inputs={n:SIM/n for n in names}
    data={k:json.loads(v.read_text()) for k,v in inputs.items()}
    idle=data['output-low-line-idle.json']['windows'][-1]
    rails={n:idle['mean_V'][n] for n in ('b_main','b_pre','screen_limited','bias_grid')}
    load=data['rated-loop-levels.json']['windows'][-1]['nodes']
    cutoff={n:load[n]['mean_V'] for n in ('b_main','b_pre','screen_limited')}
    cutoff['bias_grid']=(load['el34_ga']['mean_V']+load['el34_gb']['mean_V'])/2
    src=data['preamp-winding-restart.json']['rows']
    original,=[r for r in src if r['mains_V']==198 and r['params']['preload_ohm']==96900]
    fitted=data['output-tap-interface.json']['response_based_small_signal_screen']
    mag=fitted['magnetizing_H'],fitted['leakage_H']
    def capture(base,end,*_):
        rejected=small_signal(base,cutoff,mag,'resistor')
        assert max(rejected['plate_idle_A'])<1e-7
        rows=[]
        for family,parameters in [('rated_fixture',(40.,.020)),('response_fit',mag)]:
            for load_name in ('resistor','free_air_sample'):
                r=small_signal(base,rails,parameters,load_name)
                for value,v in zip(r['plate_idle_A'],idle['valves']):
                    assert abs(value-v['plate_A'])<.00025,(value,v['plate_A'])
                rows.append(dict(winding=family,**r))
        return dict(rows=rows,loaded_mean_cutoff_plate_A=rejected['plate_idle_A'])
    with TemporaryDirectory() as d:
        xml=str(Path(d)/'main.xml')
        subprocess.run([baseline.amp.loop.CLI,'sch','export','netlist','--format','kicadxml',
                        '-o',xml,str(baseline.amp.BOARD)],check=True)
        trace=replay_winding(original,'drawing_copper',models,xml,capture)['trace']
    result=dict(checkpoint='CB-364',hardware_verified=False,held_idle_rails_V=rails,held_loaded_rails_V=cutoff,
                source_sha256={n:sha256(p.read_bytes()).hexdigest() for n,p in inputs.items()},
                speaker_sample=MEASUREMENTS,scope='Linearized about warm low-line idle, dry input at JR1. '
                'Use only for free-air fundamental-resonance sensitivity.',**trace)
    (SIM/'speaker-resonance-small-signal.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
