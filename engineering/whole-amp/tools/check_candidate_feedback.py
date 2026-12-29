"""Measure the global feedback loop at the warm idle point with response-screened magnetics."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np

from check_hammond_feedback_windings import GRAPH, family, with_winding, verify_terminals
from check_loaded_return_mix import change
from check_output_load_response import SIM, SP, baseline, downstream, replay_winding
from check_speaker_resonance_load import winding_element, RE, RM, LM, CM

sys.path.insert(0,str(SIM.parent/'effects-loop/tools'))
from loop_probe import admittance_probe, append_elements, injections, return_ratio, run_ac
from feedback_sweep import analyze

NODES=['speaker','ot_4','pi_p1','pi_p2','ot_pa','ot_pb']
LOADS=('rated','rated_cable','rising_cable')


def load_circuit(deck,tap,load,speakers):
    if load=='rated':
        return deck
    parts=['Ccable speaker 0 2n']
    if load=='rising_cable':
        # Assumed rising load: R + (3R || sL), with 2 kHz branch corner.
        deck=change(deck,f'RLOAD SPEAKER 0 {tap}',f'RLOAD SPEAKER rise {tap}')
        parts.extend([f'Rrise rise 0 {3*tap}',f'Lrise rise 0 {3*tap/(2*math.pi*2000):.14g}'])
    if load.startswith('speaker_'):
        model=speakers[int(load.split('_')[1])]
        last='voice'
        deck=change(deck,'RLOAD SPEAKER 0 8',f'Rvoice SPEAKER {last} {RE}')
        for i,b in enumerate(model['branches']):
            node=f'coil_{i}'
            parts.extend([f'Rcoil{i} {last} {node} {b["R_ohm"]}',f'Lcoil{i} {last} {node} {b["L_H"]}'])
            last=node
        parts.extend([f'Rmotion {last} 0 {RM}',f'Lmotion {last} 0 {LM}',f'Cmotion {last} 0 {CM}'])
    return append_elements(deck,parts)


def measure(deck, *, crosscheck=False):
    freq,closed,op=run_ac(deck,NODES)
    SP.cmd('remcirc')
    zero=change(deck,'Vdry test_in 0 DC 0 AC 1','Vdry test_in 0 DC 0 AC 0')
    split=change(zero,'R31 OT_4 NFB_NODE 100000.0','R31 rx_fb NFB_NODE 100000.0')
    if 'CFB OT_4 ' in split:
        split=split.replace('CFB OT_4 ','CFB rx_fb ')
    observations={}
    shifts=[]
    for mode,test in injections(split,'rx_fb','ot_4').items():
        f,v,bias=run_ac(test,[*NODES,'rx_fb'],['vprobe'])
        SP.cmd('remcirc')
        assert np.array_equal(f,freq)
        observations[mode]=v
        shifts.extend(abs(bias[n]-op[n]) for n in NODES)
    ratio=return_ratio(observations['voltage'],observations['current'],'rx_fb')
    assert np.isfinite(ratio).all() and max(shifts)<1e-5
    metrics=analyze(freq,ratio,closed['speaker'])
    gain=abs(closed['speaker'])
    hf=(freq>=1e3)&(freq<=1e5)
    at=np.flatnonzero(hf)[np.argmax(gain[hf])]
    gm=metrics['min_gain_margin_dB']
    pm=metrics['min_unity_angle_deg']
    check=(gm is None or gm>=10) and (pm is None or pm>=45) and metrics['HF_peak_relative_1k_dB']<=3
    result=dict(deck_sha256=sha256(deck.encode()).hexdigest(),min_gain_margin_dB=gm,
                min_unity_angle_deg=pm,unity_crossings=metrics['unity_crossings'],
                negative_real_crossings=metrics['negative_real_crossings'],
                peak_dB_1k_to_100k=metrics['HF_peak_relative_1k_dB'],peak_Hz=float(freq[at]),
                max_probe_DC_shift_V=max(shifts),passes_screen=bool(check),
                response_dB_vs_1k={k:v['relative_1k_dB'] for k,v in metrics['points'].items()})
    if crosscheck:
        independent=admittance_probe(split,op['ot_4'],'rx_fb','ot_4')
        err=float(np.max(abs(ratio-independent)/np.maximum(abs(ratio),1e-7)))
        assert err<1e-4,('independent feedback probe',err)
        result['Y_matrix_relative_error']=err
        SP.cmd('remcirc')
    return result


def receiver_fixture(base,rails,pi_pf,feedback_pf):
    deck=downstream(base,rails)
    deck=change(deck,'Vdry FX_RETURN 0 DC 0 AC 1',
                'Vdry test_in 0 DC 0 AC 1\nCpa test_in pa_ac 1.1u\nRpa_out pa_ac FX_RETURN 2724\n'
                'Rbleed FX_RETURN 0 1meg\nRextra FX_RETURN 0 1meg')
    deck=winding_element(deck,'C22',pi_pf*1e-12)
    if feedback_pf:
        deck=append_elements(deck,[f'CFB OT_4 NFB_NODE {feedback_pf*1e-12}'])
    return deck


def sweep(base,rails,options,damping=(),pi_pf=47,feedback_pf=0,dcr_scale=1.,*,calibrate=True):
    deck=receiver_fixture(base,rails,pi_pf,feedback_pf)
    speakers={round(m['high_pole_Hz']):m for m in json.loads((SIM/'speaker-impedance-band.json').read_text())['models']}
    results=[]
    fixtures=[(w,with_winding(deck,w,dcr_scale)) for w in options if w['accepted']]
    # Run the passive terminal calibration before loading nonlinear device models.
    if calibrate:
        for wind,fixture in fixtures:
            wind['bench_complex_relative_error']=verify_terminals(fixture,wind,dcr_scale)
    else:
        assert all(w['bench_complex_relative_error']<1e-6 for w,_ in fixtures)
    for wind,fixture in fixtures:
        tap=wind['tap']
        for setting in (0,.5,1):
            control=winding_element(fixture,'RV9A',max(1,25000*(1-setting)))
            loads=(*LOADS,*(f'speaker_{f}' for f in speakers)) if tap==8 else LOADS
            for load in loads:
                trial=load_circuit(control,tap,load,speakers)
                if damping:
                    value,farads=damping
                    trial=append_elements(trial,[f'Rsnub OT_4 damp {value}',f'Csnub damp 0 {farads}'])
                crosscheck=setting==.5 and load=='rated' and wind['cap_pF']==50 and tap==8
                row=measure(trial,crosscheck=crosscheck)
                results.append(dict(tap=tap,cap_pF=wind['cap_pF'],presence=setting,load=load,**row))
    return results


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav','us1m'):
        parser.add_argument(name)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--feedback-pf',type=float,default=0)
    parser.add_argument('--pi-pf',type=float,default=47)
    parser.add_argument('--snubber',type=float,nargs=2,metavar=('OHM','FARAD'))
    args=parser.parse_args()
    models=(args.sic,args.us1g,args.bav,args.us1m)
    src=SIM/'preamp-winding-restart.json'
    idle=SIM/'output-low-line-idle.json'
    values=json.loads(idle.read_text())['windows'][-1]['mean_V']
    rails={n:values[n] for n in ('b_main','b_pre','screen_limited','bias_grid')}
    original,=[r for r in json.loads(src.read_text())['rows'] if r['mains_V']==198 and r['params']['preload_ohm']==96900]
    options=family()
    def capture(deck,end,*_):
        return dict(rows=sweep(deck,rails,options,args.snubber,args.pi_pf,args.feedback_pf))
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([baseline.amp.loop.CLI,'sch','export','netlist','--format','kicadxml',
                        '-o',xml,str(baseline.amp.BOARD)],check=True)
        rows=replay_winding(original,'drawing_copper',models,xml,capture)['trace']['rows']
    result=dict(checkpoint='CB-365',hardware_verified=False,damping_at_4ohm_RC=args.snubber,pi_pF=args.pi_pf,feedback_pF=args.feedback_pf,held_idle_rails_V=rails,
                drawing='https://www.hammfg.com/files/parts/pdf/1650HA.pdf',graph_filters=GRAPH,
                source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (src,idle,SIM/'output-tap-interface.json',SIM/'speaker-impedance-band.json')},
                families=options,rows=rows)
    target=SIM/'candidate-feedback.json'
    if args.snubber or args.pi_pf!=47 or args.feedback_pf:
        target=args.output or parser.error('Choose --output for a compensation comparison.')
    target.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
