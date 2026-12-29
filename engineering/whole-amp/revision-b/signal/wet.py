"""Reconnect the calibrated LM13700 cell to the one-stage Mable and both K3 contact models."""
import json
from pathlib import Path
import sys
import numpy as np
import return_model as rm

EX=rm.m.WHOLE/'expression-control'
sys.path.insert(0,str(EX/'tools'))
import check_panel_wet_calibration as cal
from check_loaded_expression_audio import ac, connect, STOCK
from return_model import fixture_hash, trial
from hashlib import sha256

STATES={'open':(1e12,1e12),'mute':(.1,.1),'first only':(.1,1e12),'second only':(1e12,.1)}
POINTS=[20,80,440,1000,5000,10000,20000]
C=cal.base
NAMES=C.NODES
S=NAMES.index('speaker')
K=cal.IDX


def host(original,contacts,screen=1874):
    a,b=STATES[contacts]
    d=rm.replace(original,'RMUTE',a)
    d=rm.replace(d,'Rfinal',b)
    d=rm.replace(rm.replace(d,'R41',screen),'R42',screen)
    d=trial.change(d,'.temp 85','.temp 27')
    assert 'R609 ' not in d
    responses={}
    hashes={}
    for source in ('pedal','tank','injection','output_voltage'):
        net=trial.change(d,'VINPUT pedal 0 DC 0 AC 1',f'VINPUT pedal 0 DC 0 AC {int(source=="pedal")}')
        net=trial.change(net,'VTANK tanksrc 0 DC 0 SIN(0 0.0 1000 0 0 0)',f'VTANK tanksrc 0 DC 0 AC {int(source=="tank")}')
        outputs=[f'v({n})' for n in NAMES]
        if source in ('tank','pedal') and contacts=='open':
            stock=trial.change(net,'RWB wetw 0 100000','RWB wetw 0 100000\nR609 wetw 0 1meg')
            responses['stock',source]=ac(stock,outputs)[0]
            hashes['stock '+source]=fixture_hash(stock)
        for name in STOCK:
            if not name.startswith('R609 '):
                net=trial.change(net,name,'* wet cell port')
        cut=f'Iexpr 0 recout DC 0 AC {int(source=="injection")}\nVexpr wetbuf 0 DC 0 AC {int(source=="output_voltage")}'
        deck=trial.change(net,'.end',cut+'\n.end')
        responses['cut',source]=ac(deck,outputs+['vexpr#branch'])[0]
        hashes[source]=fixture_hash(deck)
    return responses,hashes


def main(folder):
    original,leg,y=rm.make(rm.original(folder))
    C.FREQ=cal.FREQ
    modes={}
    fixtures={}
    for key in STATES:
        modes[key],fixtures[key]=host(original,key)
        print('host',key,flush=True)
    reference=modes['open']['stock','tank'][:,S]
    dry_ref=modes['open']['stock','pedal'][:,S]
    def error(r):
        cell,_=cal.ac_cell(r,0)
        wet=connect(modes['open'],cell,'tank')
        return float(abs(wet[K,S])/abs(reference[K])-1)
    ideal=float(cal.bracketed_zero(error,202550.,242000.,.01))
    matched=read('panel-wet-commands')['rounded_matched_feedback_ohm']
    trim_error=error(matched)
    assert abs(trim_error)<.001 and abs(ideal-matched)<4000
    print('feedback',matched,flush=True)
    rows=[]
    selection=read('pedal-port-validation')
    off=read('panel-wet-commands')
    assert len(selection['selector_states'])==36
    for target in [0.,.005,1.25,2.5,3.75,4.995,5.]:
        mat,dc=cal.ac_cell(matched,target)
        for state,response in modes.items():
            wet=connect(response,mat,'tank')[:,S]
            dry=connect(response,mat,'pedal')[:,S]
            frac=abs(wet/reference)
            dry_change=20*np.log10(abs(dry/dry_ref))
            assert np.isfinite(frac).all() and np.isfinite(dry_change).all()
            rows.append(dict(target_V=target,K3_shunts=state,wet_ratio_1k=float(frac[K]),
                maximum_wet_ratio=float(max(frac)),peak_wet_speaker_V_for_10mV_pickup=.01*float(max(abs(wet))),
                peak_at_Hz=int(cal.FREQ[np.argmax(abs(wet))]),dry_max_abs_dB=float(max(abs(dry_change))),
                wet_buffer_dc_V=dc['out'],
                wet_dB_at_1k=float(20*np.log10(max(1e-16,frac[K]))),
                points=[dict(hz=hz,wet_ratio=float(frac[hz//20-1]),dry_delta_dB=float(dry_change[hz//20-1])) for hz in POINTS]))
        print('level',target,[(r['K3_shunts'],round(r['wet_dB_at_1k'],4)) for r in rows[-4:]],flush=True)
    open_rows=[r for r in rows if r['K3_shunts']=='open']
    differences=[b['wet_ratio_1k']-a['wet_ratio_1k'] for a,b in zip(open_rows,open_rows[1:])]
    # Preserve the strict test even when the last two dry targets fall below the model floor.
    assert max(differences[:-1])<0 and all(r['wet_ratio_1k']<1e-6 for r in open_rows[-2:])
    result=dict(scope='27 C linearized host. CB-495 fixed DC supplies, 8 ohm load, R41 and R42 changed to 1874 ohms. Full timing filter and 560 ohm R616. LM13700 two-port replaces R609 and panel audio. Test independent 5 V OFF command while both K3 shunts stay open. 1000 bins at 20 Hz spacing. Tank drive and pickup remain independent.',
       limitations='K3 static resistances. Endpoint errors are injected. No mechanical contact timing, switching click, magnetic saturation, actual wet calibration, acoustic path, controller power fault or physical sign-off.',
       hardware_verified=False,strict_monotonic_1k=max(differences)<0,dry_change_fraction=differences[-1],targets=POINTS,frequency_steps=len(cal.FREQ),calibration_Vrms=y,
       nominal_leg_ohm=leg,matched_feedback_ohm=matched,ideal_feedback_ohm=ideal,trim_error_fraction=trim_error,states=STATES,fixtures=fixtures,rows=rows,
       stuck_on_5V_command=open_rows[-1],stuck_on_error_5mV=open_rows[-2],max_dry_delta_dB=max(r['dry_max_abs_dB'] for r in rows),
       contacts_released_at_command_zero=next(r for r in rows if r['target_V']==0 and r['K3_shunts']=='mute'),
       old_endpoint_model=off['rounded_matched_feedback_ohm'],selector_routes=len(selection['selector_states']),
       inputs={p.name:sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),Path(rm.__file__),Path(cal.__file__),Path(C.__file__)]})
    (rm.m.OUT/'wet-verified.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


def read(name):
    return json.loads((EX/'results'/(name+'.json')).read_text())


if __name__=='__main__':
    raise SystemExit('Run seed.py with the scratch folder to check both matrix columns and the CB473 voltages first.')
