"""CB-133. Test a two-pole selector after independently buffered channel dividers."""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from check_pedal_loop import MODEL, MODULE, sp

# Pin numbers follow the Omron bottom-view contact diagram. NC is the clean channel.
POLES = {'send': {'common':4, 'clean':6, 'dirty':8}, 'normal': {'common':13, 'clean':11, 'dirty':9}}


def selector_lines(sources, controls, *, raw_to_bus_pf=0, raw_to_input_pf=0, open_pf=5,
            channel_offset=0, short_send=False, isolated_dc=True, common_feed=False, fixed_channel=None,
            independent_controls=False, throw_ohm=100, contact_ohm=.05):
    lines = ['Two-pole channel selector', '.temp 25', '.options method=gear reltol=.0001',
             f'.include "{MODEL}"', 'Vp pos 0 15', 'Vn neg 0 -15', *controls,
             f'.model contact sw(Ron={contact_ohm} Roff=1e12 Vt=.5 Vh=.02)']
    for ch, source in zip(('clean','dirty'), sources):
        lines += [f'V{ch} source_{ch} 0 {source}', f'Rsrc_{ch} source_{ch} raw_{ch} 100k',
                  f'Rtop1_{ch} raw_{ch} u1_{ch} 3.3meg', f'Rtop2_{ch} u1_{ch} u2_{ch} 3.3meg',
                  f'Rtop3_{ch} u2_{ch} tap_{ch} 3.3meg']
        low = '221k' if isolated_dc else '200k'
        lines += [f'Rlow1_{ch} tap_{ch} 0 {low}', f'Rlow2_{ch} tap_{ch} 0 {low}']
        if isolated_dc:
            lines += [f'Cblock_{ch} tap_{ch} input_{ch} 100n', f'Rbias_{ch} input_{ch} 0 1meg']
        input_node = f'input_{ch}' if isolated_dc else f'tap_{ch}'
        offset = channel_offset if ch == 'clean' else -channel_offset
        lines += [f'Voffset_{ch} plus_{ch} {input_node} {offset}',
                  f'X_{ch} plus_{ch} out_{ch} pos neg out_{ch} OPAx134']
        if common_feed:
            lines += [f'Rseries_{ch} out_{ch} contact_{ch} 100',
                      f'S_{ch} contact_{ch} common ctrl_{ch} 0 contact',
                      f'Cgap_{ch} contact_{ch} common {open_pf}p']
        else:
            for bus, pins in POLES.items():
                throw = f"p{pins[ch]}"
                control = f"ctrl_{throw}" if independent_controls else f"ctrl_{ch}"
                contact = (f'S{throw} {throw} {bus} {control} 0 contact' if fixed_channel is None
                           else f'Rstate{throw} {throw} {bus} {contact_ohm if ch==fixed_channel else "1e12"}')
                lines += [f'R{throw} out_{ch} {throw} {throw_ohm}',
                          contact,
                          f'Cgap{throw} {throw} {bus} {open_pf}p']
    if common_feed:
        lines += ['Rsend common send 100','Rnormal common normal 100']
    if raw_to_bus_pf:
        lines.append(f'Craw_bus raw_dirty normal {raw_to_bus_pf}p')
    if raw_to_input_pf:
        target = 'input_clean' if isolated_dc else 'tap_clean'
        lines.append(f'Craw_input raw_dirty {target} {raw_to_input_pf}p')
    lines += [f'Rped send 0 {".01" if short_send else "10k"}','Cped send 0 2n',
              'Rnormal_load normal 0 1meg','Cnormal normal 0 500p','.end']
    return lines


def fixture(sources, controls, **options):
    sp.load('\n'.join(selector_lines(sources, controls, **options)))


def selected(ch):
    return [f'Vctrl_{channel} ctrl_{channel} 0 {int(channel == ch)}' for channel in ('clean','dirty')]


def ac(raw_input_pf, raw_bus_pf, gap_pf):
    gains = []
    for ch in ('clean','dirty'):
        fixture([f'DC 0 AC {int(ch==a)}' for a in ('clean','dirty')], selected('clean'),
                raw_to_input_pf=raw_input_pf, raw_to_bus_pf=raw_bus_pf, open_pf=gap_pf, fixed_channel='clean')
        values = []
        for hz in [82.4, 1000, 20000]:
            sp.cmd(f'ac lin 1 {hz} {hz}')
            values.append(abs(sp.vector('v(normal)')[0]))
        gains.append(values)
        sp.cmd('destroy all')
    assert all(.009 < gain < .011 for gain in gains[0]), gains
    return dict(raw_to_input_pF=raw_input_pf, raw_to_normal_pF=raw_bus_pf, contact_pF=gap_pf,
                frequencies_Hz=[82.4,1000,20000], selected_V_per_V=gains[0],
                off_relative_to_selected_dB=[20*math.log10(b/a) for a,b in zip(*gains)])


def loaded(hz, short, common):
    fixture([f'SIN(0 135 {hz})','0'], selected('clean'), short_send=short, common_feed=common)
    end = 18/hz
    sp.cmd(f'tran {1/(hz*220)} {end} {end/2}')
    t = np.asarray(sp.vector('time'))
    assert t[-1] >= end*.999999
    grid = np.arange(1600)*4/(hz*1600)+13/hz
    amplitudes = {}
    for node in ('normal','send'):
        wave=np.interp(grid,t,sp.vector(f'v({node})'))
        amplitudes[node]=float(abs(2*np.mean(wave*np.exp(-2j*np.pi*hz*grid))))
    sp.cmd('destroy all')
    return dict(hz=hz, send_shorted=short, shared_series_control=common, fundamental_Vpk=amplitudes)


def transfer(raw_voltage, transition, *, isolated_dc, source_rise=.001, live_note=False, max_step=10e-6):
    # The times are sensitivity cases. Actual relay arms and bounce are unmeasured.
    t0 = .01
    delay = .001
    # Dirty to clean, 1 ms transfer gap and one 0.2 ms interruption on closure.
    def points(time_values):
        return 'PWL('+' '.join(f'{t:.9g} {v}' for t,v in time_values)+')'
    command = [f'Vctrl_dirty ctrl_dirty 0 '+points([(0,1),(transition,1),(transition+1e-6,0)]),
               f'Vctrl_clean ctrl_clean 0 '+points([(0,0),(transition+delay,0),(transition+delay+1e-6,1),
                   (transition+delay+.0003,1),(transition+delay+.000301,0),
                   (transition+delay+.0005,0),(transition+delay+.000501,1)])]
    source = points([(0,0),(t0,0),(t0+source_rise,raw_voltage)])
    if live_note:
        source = 'SIN(0 135 1000)'
    fixture([source,'0'], command, isolated_dc=isolated_dc, channel_offset=.002)
    end = transition+.010
    sp.cmd(f'tran {min(5e-6,max_step)} {end} {transition-.001} {max_step}')
    time = np.array(sp.vector('time'))
    assert time[-1] >= end*.999999
    send = np.array(sp.vector('v(send)'))
    normal = np.array(sp.vector('v(normal)'))
    contact = max(float(np.max(np.abs(np.array(sp.vector(f'v(p{pins[ch]})')) -
                                         np.array(sp.vector(f'v({bus})')))))
                  for bus,pins in POLES.items() for ch in ['clean','dirty'])
    # Evaluate the signal jump across each commanded edge. The separate window peak
    # also includes wanted audio for a playing channel.
    edges = [transition, transition+delay, transition+delay+.0003, transition+delay+.0005]
    jumps = [float(np.interp(edge+5e-6,time,normal)-np.interp(edge-5e-6,time,normal)) for edge in edges]
    pre = time <= transition
    assert np.any(pre)
    result=dict(raw_step_V=raw_voltage, source_rise_s=source_rise, switch_time_s=transition, live_1kHz=live_note,
                dc_block=isolated_dc, max_step_s=max_step, max_contact_difference_V=contact, normal_edge_change_10us_V=jumps,
                normal_max_change_from_pre_V=float(np.max(abs(normal-normal[pre][-1]))),
                send_max_change_from_pre_V=float(np.max(abs(send-send[pre][-1]))))
    sp.cmd('destroy all')
    return result


def run():
    isolation = [ac(tap,bus,gap) for tap,bus in [(0,0),(0,.1),(.001,.1),(.01,.1),(.1,.1)]
                 for gap in [1,5]]
    loads = [loaded(hz,short,common) for hz in (1000,20000) for common in [False,True] for short in [False,True]]
    for full,short in zip(loads[::2],loads[1::2]):
        loss=20*math.log10(short['fundamental_Vpk']['normal']/full['fundamental_Vpk']['normal'])
        short['normal_loss_dB']=loss
        if full['shared_series_control']:
            assert loss < -3
        else:
            assert abs(loss) < .5 and short['fundamental_Vpk']['send'] < .001
    # Bias perturbations are additive to the nominal model, for a differential offset trial.
    moves = [transfer(0,.02,isolated_dc=True),transfer(0,.06025,isolated_dc=True,live_note=True)]
    for volts,rise in [(209,.001),(320,.010),(320,.100)]:
        for when in [.025,.600]:
            for block in [False,True]:
                moves.append(transfer(volts,when,isolated_dc=block,source_rise=rise))
    assert max(r['max_contact_difference_V'] for r in moves)<5
    fine=[transfer(320,.025,isolated_dc=True,source_rise=.010,max_step=.125e-6),
          transfer(0,.06025,isolated_dc=True,live_note=True,max_step=.125e-6)]
    for row in fine:
        coarse=next(r for r in moves if all(row[key]==r[key] for key in
                    ('raw_step_V','source_rise_s','switch_time_s','live_1kHz','dc_block')))
        assert abs(row['normal_max_change_from_pre_V']-coarse['normal_max_change_from_pre_V'])<.001
    return dict(checkpoint='CB-133', fine_step_controls=fine, model_sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest(),
                factory_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                active_native_circuit_changed=False, contact_map=POLES, isolation=isolation, loaded=loads,
                transfers=moves, temperature_C=25,
                limits='Ideal two-arm timing, equal closed-contact resistance, ideal rails, assumed stray capacitances and raw-source envelopes. No coil transient, package coupling, measured pop limit or physical wiring.')


if __name__=='__main__':
    report=run()
    (MODULE/'review/buffered-selector.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(report['isolation']),len(report['loaded']),len(report['transfers']))
