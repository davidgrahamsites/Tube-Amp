"""Check both native input channels and the independent effects return at the rated-port levels."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from check_return_swing_budget import AMP, BOARD, build, channel_section, change, loop, sp
from replay_return_overload import tracking

FREQ = (82.4, 1000, 5000, 10000, 20000)
SIM = AMP/'simulation'


def spectrum(deck, nodes):
    sp.load(deck)
    sp.cmd('op')
    rows = []
    for hz in FREQ:
        sp.cmd(f'ac lin 1 {hz} {hz}')
        assert abs(float(np.real(sp.vector('frequency')[-1]))-hz)<1e-6
        values = {n:complex(sp.vector('v('+n+')')[-1]) for n in nodes}
        assert all(np.isfinite(v) for v in values.values())
        rows.append((hz,values))
    sp.cmd('destroy all')
    sp.cmd('remcirc')
    return rows


def pot(deck, ref, total, setting):
    for suffix, fraction in [('A',1-setting),('B',setting)]:
        row, = [line for line in deck.splitlines() if line.startswith(ref+suffix+' ')]
        deck = change(deck,row,row.rsplit(' ',1)[0]+f' {max(1,total*fraction):g}')
    return deck


def settings(channel):
    # Sweep independent control endpoints; retain the common reference position.
    pots = [('RV1',250000),('RV2',1000000)] if channel=='clean' else [
        ('RV4',1000000),('RV5',250000),('RV6',1000000),('RV7',25000)]
    yield {},1
    for value in (.1,0):
        yield {},value
    for endpoints in product((0,1),repeat=len(pots)):
        yield {ref:(total,v) for (ref,total),v in zip(pots,endpoints)},1


def front_channels(models, xml, bpre):
    rows = []
    for channel in ('clean','dirty'):
        native = channel_section(build([*models[:2],xml,channel,9,1,1000,192]))
        native = change(native,'VPRE B_PRE 0 267.11',f'VPRE B_PRE 0 {bpre:.10g}')
        volume_ref = 'RV3' if channel=='clean' else 'RV8'
        for tones,volume in settings(channel):
            deck = pot(native,volume_ref,1000000,volume)
            for ref,(total,value) in tones.items():
                deck = pot(deck,ref,total,value)
            routes = ('normal','unity_pedal','independent_return') if not tones and volume==1 else ('normal',)
            for route in routes:
                net = deck
                if route!='normal':
                    driver = 'Epedal pedal 0 external_send 0 1' if route=='unity_pedal' else 'Vpedal pedal 0 AC 1'
                    net = change(net,'Rjack_normal jack_normal jack_tip .05',driver+'\nRpedal pedal jack_tip 100')
                if route=='independent_return':
                    net = change(net,'VSOURCE PICKUP 0 DC 0 AC 1 SIN(0 0.009 1000)','VSOURCE PICKUP 0 0')
                transfer = []
                nodes = ('input','external_send','jack_tip','low')
                for hz,v in spectrum(net,nodes):
                    sample = dict(hz=hz,**{n+'_V_per_V':abs(v[n]) for n in nodes})
                    if route=='independent_return':
                        sample['J4_with_cable_ohm'] = abs(100*v['jack_tip']/(1-v['jack_tip']))
                    else:
                        sample['guitar_with_cable_ohm'] = abs(20000*v['input']/(1-v['input']))
                    transfer.append(sample)
                rows.append(dict(channel=channel,volume=volume,route=route,
                                 control_fractions={ref:v for ref,(_,v) in tones.items()},
                                 deck_sha256=sha256(net.encode()).hexdigest(),points=transfer))
    return rows


def receiver(models, rated):
    # Use the tested CB-217 grounded-PA overload reference, with its original 1 M bleed.
    rows = []
    for rail,sign in product((300,320),(-1,1)):
        deck = tracking.pa.build((*models,True,2,'both',rail,1000))
        deck = tracking.feedback(deck,10,sign,12.5*(1+.1*sign),267,.02515)
        nodes = ('input6','low','preout','fx_return','mix_out')
        transfer = []
        for hz, v in spectrum(deck,nodes):
            assert abs(v['input6']-1)<1e-6
            transfer.append(dict(hz=hz,**{n+'_V_per_V':abs(v[n]) for n in nodes}))
        # Replay a sine at the actual coupled model's return-jack level.
        tip = rated['jack_tip']['fundamental_Vpk']
        applied = change(deck,'VINPUT input6 0 dc 0 ac 1 SIN(0 1.35 1000)',
                         f'VINPUT input6 0 dc 0 ac 1 SIN(0 {tip:.12g} 1000)')
        applied = applied.replace('.options method=trap maxord=2','.options method=gear maxord=2')
        sp.load(applied)
        sp.cmd('save v(low) v(preout) v(fx_return) v(mix_out)')
        sp.cmd('tran 3.90625u .16 .138 3.90625u')
        t=np.asarray(sp.vector('time'))
        assert t[0]<=.14 and t[-1]>=.16-1e-9
        windows=[]
        for start in (.14,.15):
            grid=start+np.arange(2560)/256000
            values={}
            for n in nodes[1:]:
                wave=np.interp(grid,t,sp.vector('v('+n+')'))
                harmonics=2*np.abs(np.fft.rfft(wave)[np.arange(1,11)*10])/len(wave)
                values[n]=dict(Vpk=float(harmonics[0]),thd_pct=float(100*np.linalg.norm(harmonics[1:])/harmonics[0]))
            windows.append(values)
        sp.cmd('destroy all')
        sp.cmd('remcirc')
        rows.append(dict(rail_V=rail,feedback_corner=sign,deck_sha256=sha256(deck.encode()).hexdigest(),
                         points=transfer,input_Vpk=tip,windows=windows,transient_deck_sha256=sha256(applied.encode()).hexdigest()))
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav'):
        parser.add_argument(name)
    models=tuple(vars(parser.parse_args()).values())
    ref=SIM/'rated-loop-levels.json'
    rated=json.loads(ref.read_text())['windows'][-1]['nodes']
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(BOARD)],check=True)
        channels=front_channels(models,xml,rated['b_pre']['mean_V'])
    model_paths = [*map(Path,models), SIM/'models/dm12ax7s.inc',
                   AMP.parent/'solid-state-reverb/simulation/models/OPAx134.LIB']
    result=dict(checkpoint='CB-363',hardware_verified=False,source_sha256={ref.name:sha256(ref.read_bytes()).hexdigest()},
                model_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in model_paths},
                bpre_V=rated['b_pre']['mean_V'],front=channels,receiver=receiver(models,rated),
                conditions='Front: 20 kΩ pickup, 470 pF input cable, J3 10 kΩ / 2 nF load, J4 500 pF; '
                           'CB-213 loaded 48 kΩ receiver boundary. Unity pedal senses J3 and drives J4 through 100 Ω. '
                           'Receiver: CB-217 powered intact grounded reference, independent voltage at input6, '
                           'no physically measured tank, tubes or output transformer.')
    (SIM/'channel-loop-envelope.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
