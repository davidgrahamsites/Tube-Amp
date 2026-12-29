"""Compare a free-air loudspeaker resonance with an 8 ohm resistor in the powered amp."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
import math
from pathlib import Path
import subprocess
import re

import numpy as np
from tempfile import TemporaryDirectory

from check_output_copper_drive import SIM, SP, baseline, replay_winding
from check_loaded_return_mix import change

MEASUREMENTS = 'https://www.tonestack.net/articles/guitar-cabs-miking/celestion-seventy-80.html'
DATASHEET = 'https://celestion.com/product/seventy-80/'
RE, FS, ZMAX, QMS = 5.6, 94., 101., 13.6
RM = ZMAX - RE
LM = RM / (2*math.pi*FS*QMS)
CM = QMS / (2*math.pi*FS*RM)


def winding_element(net, ref, value):
    old, = [line for line in net.splitlines() if line.startswith(ref+' ')]
    return change(net,old,old.rsplit(' ',1)[0]+f' {value:.16g}')


def terminal_load(deck, load):
    parts='Rtest voice 0 8'
    if load=='free_air_sample':
        parts=f'Rvoice voice motion {RE}\nRmotion motion 0 {RM}\nLmotion motion 0 {LM:.16g}\nCmotion motion 0 {CM:.16g}'
    return change(deck,'RLOAD SPEAKER 0 8.0','Vload_sense SPEAKER voice 0\n'+parts)


def set_magnetics(deck, magnetics):
    lm,leak=magnetics
    for ref,value in (('LPA',lm/4),('LPB',lm/4),('LSLOW',lm*4/6600),
                      ('LSHIGH',lm*(math.sqrt(8)-2)**2/6600),('LLA',leak/2),('LLB',leak/2)):
        deck=winding_element(deck,ref,value)
    return deck


def trial(job, base, tip, magnetics):
    load,hz,step=job
    deck=terminal_load(base,load)
    deck = set_magnetics(deck,magnetics)
    deck,n=re.subn(r'(?m)^Bsource PICKUP 0 V=.*$','Vpickup PICKUP 0 0',deck)
    assert n==1
    jack=f'Bpedal pedal 0 V={tip:.12g}*V(envelope)*sin({2*math.pi*hz:.16g}*time)\nRpedal pedal jack_tip 100'
    deck=change(deck,'Rjack_normal jack_normal jack_tip .05',jack)
    case=dict(load=load,hz=hz,step_s=step,deck_sha256=sha256(deck.encode()).hexdigest())
    SP.load(deck)
    SP.cmd('option itl4=300')
    nodes=('jack_tip','fx_return','b_main','screen_limited','speaker','ot_4','k_a','k_b')
    SP.cmd('save i(vload_sense) '+' '.join('v('+n+')' for n in nodes))
    end=5.8
    SP.cmd(f'tran {step} {end} .79 {step}')
    t=np.asarray(SP.vector('time'))
    if len(t)<2 or t[0]>.8 or t[-1]<end-1e-8:
        diagnostics=SP.logs[-14:]
        SP.cmd('destroy all')
        SP.cmd('remcirc')
        return dict(**case,status='incomplete transient',end_s=float(t[-1]) if len(t) else None,
                    start_s=float(t[0]) if len(t) else None,diagnostics=diagnostics)
    raw={n:np.asarray(SP.vector('v('+n+')')) for n in nodes}
    raw['voice_A']=np.asarray(SP.vector('i(vload_sense)'))
    assert all(np.isfinite(v).all() for v in raw.values())
    bins=round(2.5*hz)
    assert abs(2.5*hz-bins)<1e-9
    windows=[]
    for start in (.8,3.3):
        count=125000
        grid=start+2.5*np.arange(count)/count
        w={n:np.interp(grid,t,v) for n,v in raw.items()}
        z={n:2*np.fft.rfft(v)[bins]/count for n,v in w.items()}
        h=2*np.abs(np.fft.rfft(w['speaker'])[bins*np.arange(1,11)])/count
        load_z=z['speaker']/z['voice_A']
        jw=2j*math.pi*hz
        expected=8.0 if load=='resistor' else RE+1/(1/RM+1/(jw*LM)+jw*CM)
        error=abs(load_z-expected)
        windows.append(dict(J4_Vpk=abs(z['jack_tip']),JR1_Vpk=abs(z['fx_return']),
                            speaker_Vpk=abs(z['speaker']),tap4_Vpk=abs(z['ot_4']),load_Apk=abs(z['voice_A']),
                            impedance_ohm=[load_z.real,load_z.imag],impedance_error_ohm=error,B_main_mean_V=float(w['b_main'].mean()),
                            screen_supply_mean_V=float(w['screen_limited'].mean()),
                            fundamental_real_W=.5*(z['speaker']*z['voice_A'].conjugate()).real,
                            total_real_W=float(np.mean(w['speaker']*w['voice_A'])),
                            voltage_THD_pct=100*float(np.linalg.norm(h[1:])/h[0])))
    SP.cmd('destroy all')
    SP.cmd('remcirc')
    valid=windows[-1]['impedance_error_ohm']<.1
    return dict(**case,status='complete' if valid else 'impedance discrepancy',end_s=float(t[-1]),windows=windows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav','us1m'):
        parser.add_argument(name)
    models=tuple(vars(parser.parse_args()).values())
    inputs={name:SIM/name for name in ('rated-loop-levels.json','output-tap-interface.json','output-copper-drive.json','preamp-winding-restart.json')}
    j={name:json.loads(p.read_text()) for name,p in inputs.items()}
    vals=j['rated-loop-levels.json']['windows'][-1]['nodes']
    candidate,=[r for r in j['output-copper-drive.json']['rows'] if r['mode']=='drawing_copper' and r['mains_V']==198]
    original,=[r for r in j['preamp-winding-restart.json']['rows'] if r['deck_sha256']==candidate['original_CB354_deck_sha256']]
    fitted=j['output-tap-interface.json']['response_based_small_signal_screen']
    def probe(deck,end,*_):
        assert sha256(deck.encode()).hexdigest()==candidate['attempts'][0]['deck_sha256']
        return {'base':deck}
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([baseline.amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(baseline.amp.BOARD)],check=True)
        trace=replay_winding(original,'drawing_copper',models,xml,probe)['trace']
    tip=vals['jack_tip']['fundamental_Vpk']
    jobs=[(load,hz,2e-5) for hz in (82.4,94.,110.) for load in ('resistor','free_air_sample')]
    jobs += [(load,94.,1e-5) for load in ('resistor','free_air_sample')]
    params=(fitted['magnetizing_H'],fitted['leakage_H'])
    with ProcessPoolExecutor(max_workers=3) as pool:
        rows=[]
        for result in pool.map(partial(trial,base=trace['base'],tip=tip,magnetics=params),jobs):
            rows.append(result)
            print(result['load'],result['hz'],result['step_s'],result['status'],result.get('end_s'),
                  [r['impedance_error_ohm'] for r in result.get('windows',[])],result.get('diagnostics',[])[-4:],flush=True)
    result=dict(checkpoint='CB-364',hardware_verified=False,measured_sample_source=MEASUREMENTS,manufacturer_source=DATASHEET,
                measured_sample=dict(Re_ohm=RE,Fs_Hz=FS,Zmax_ohm=ZMAX,Qms=QMS,Qes=.81,Qts=.77),
                manufacturer_8ohm=dict(Re_ohm=6.1,Fs_Hz=85.),magnetics_H=params,
                mains_V=198,external_pedal_source_Vpk=tip,source_ohm=100,
                rejected_frozen_rail_AC='At the CB-363 loaded mean rails and mean grid bias the 6CA7 model has zero idle current. '
                                        'An AC linearization about cutoff gives no meaningful gain at the tested drive.',
                source_sha256={n:sha256(p.read_bytes()).hexdigest() for n,p in inputs.items()},rows=rows,
                scope='Full dynamic rails and six tubes with equivalent midband PA and the response-fitted linear transformer. '
                      'A passive free-air fundamental-resonance model at three frequencies. No cabinet, high-frequency voice-coil '
                      'inductance, large-excursion speaker behavior, core saturation or measured installed performance.')
    (SIM/'speaker-resonance-load.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
