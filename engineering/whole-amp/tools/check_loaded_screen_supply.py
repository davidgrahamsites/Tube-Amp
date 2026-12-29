"""Couple the regulated screen port, controller loading and steering diodes into the six-tube model."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_combined_amp_heaters import amp, trial
from check_screen_start_clamp import read_model, SHA

SIM=amp.AMP/'simulation'
OBS=('screen_mon','pass_heat','screen_aux','regulated_probe','sense_div_ma','fallback_ma','coil_gate_ma')


def add_guard(deck, diode, guard_cap=330e-9):
    # The cold-start catch diode is upstream of the common series regulator.
    for pin in ('EL34_SA','EL34_SB'):
        assert pin in deck
    guard=f"""Vcatch b_screen guard 0
Dcatch guard b_main DI_US1M
DsteerA EL34_SA screen_mon DI_US1M
DsteerB EL34_SB screen_mon DI_US1M
Cmonitor screen_mon 0 {guard_cap}
Rmonitor screen_mon 0 4.0249meg
Rdumpoff screen_mon scr_off 3300
Bscrleak scr_off 0 I=100u*min(1,max(0,V(scr_off)))
* The independent 12 V backup shunt consumes raw HT even with 24 V available.
Bfallback b_screen 0 I=max(0,V(b_screen)-10)/86100
Bfm fallback_ma 0 V=1000*max(0,V(b_screen)-10)/86100
{diode}
"""
    assert deck.count('\n.end\n') == 1
    return deck.replace('\n.end\n','\n'+guard+'\n.end\n')


def with_terminal_supply(deck, diode, drop, ceiling=374.44, guard_cap=330e-9):
    old = 'Bdrop B_SCREEN screen_limited V=max(0,V(B_SCREEN)-375)'
    assert deck.splitlines().count(old) == 1
    # Bound DC control current by taking the low ends of the 246k and 330k
    # bias strings to zero. Actual base and emitter potentials are positive.
    # The 150k gate branch sinks at most the raw-to-output voltage divided by 150k.
    new=f"""Bdrop b_screen scr_pass V=max(min({drop},max(0,V(b_screen))),V(b_screen)-{ceiling})
Vpass scr_pass screen_limited 0
Rbase_all b_screen 0 246k
Remit_all b_screen 0 330k
Bpull b_screen 0 I=max(0,V(b_screen,screen_limited))/150k
Rdivider screen_limited 0 150704.99
Routcap screen_limited scr_co 47
Coutcap scr_co 0 100n
Bheat pass_heat 0 V=V(b_screen,screen_limited)*I(Vpass)
Baux screen_aux 0 V=1000*(V(b_screen)/246k+V(b_screen)/330k+max(0,V(b_screen,screen_limited))/150k+max(0,V(b_screen)-10)/86100+V(screen_limited)/150704.99)
Blimobs regulated_probe 0 V=V(screen_limited)
Bdivobs sense_div_ma 0 V=1000*V(screen_limited)/150704.99
Bgateobs coil_gate_ma 0 V=1000*max(0,V(b_screen,screen_limited))/150k"""
    return add_guard(deck.replace(old,new),diode,guard_cap)


def collect(window, include_losses=False):
    result=dict(power_W=float(window['fundamental_W']),thd_pct=window['thd_pct'],
        raw_V=window['b_screen']['mean'],regulated_V=window['regulated_probe']['mean_V'],
        monitor_peak_V=window['screen_mon']['max_V'],fallback_mA=window['fallback_ma']['mean_V'],
        bias_and_guard_mA=window['screen_aux']['mean_V'],pass_mean_W=window['pass_heat']['mean_V'],
        pass_peak_W=window['pass_heat']['max_V'],ht_upper_A=window['ht_upper_Arms'],
        ht_lower_A=window['ht_lower_Arms'],screen_W=[window[k]['screen_W'] for k in 'ab'],
        screen_pin_peak_V=[window[k]['screen_peak_V'] for k in 'ab'],
        cathode_mA=[window[k]['cathode_mA'] for k in 'ab'])
    if include_losses:
        result.update(feedback_divider_mA=window['sense_div_ma']['mean_V'],gate_pull_mA=window['coil_gate_ma']['mean_V'],
                      plate_W=[window[k]['plate_W'] for k in 'ab'],screen_current_mA=[window[k]['screen_mA'] for k in 'ab'],
                      screen_resistor_W=[window[k]['screen_resistor_W'] for k in 'ab'])
    return result


def operating_point(selector, line, drive, duration, drop, models, xml, diode, *, fixture=None,
                    case_name='loaded_screen', screen_resistance=2200, extra_probes=(), steps_per_cycle=128):
    base=(models[:2],xml,case_name,line,drive,0,steps_per_cycle)
    attach=partial(with_terminal_supply,diode=diode,drop=drop) if fixture is None else fixture
    row=trial((base,models[2],selector,duration),add_network=attach,extra_observations=OBS+tuple(extra_probes),
              screen_resistance=screen_resistance)
    if 'simulation' not in row:
        return dict(input_mVpk=drive,seconds=duration,unresolved=row['unresolved'])
    result=dict(input_mVpk=float(drive),seconds=duration,deck_sha256=row['deck_sha256'],
                final=collect(row['simulation']['final'],screen_resistance!=2200),
                prior=collect(row['simulation']['prior'],screen_resistance!=2200))
    if extra_probes:
        for window in ('prior','final'):
            result[window]['additional_probes']={name:row['simulation'][window][name] for name in extra_probes}
    print(case_name,selector,line,round(drive,5),duration,result['final']['power_W'],result['final']['thd_pct'],flush=True)
    return result


def audio_case(job, models, xml, diode, *, screen_resistance=2200, fixture=None, extra_probes=(), match_power=False):
    selector,line,drive=job
    drop=6.
    results=[]
    slope=3.15
    tune=match_power or line<1
    duration=2.4 if tune else 3.2
    for _ in range(5 if tune else 1):
        r=operating_point(selector,line,drive,duration,drop,models,xml,diode,
                          screen_resistance=screen_resistance,fixture=fixture,extra_probes=extra_probes)
        results.append(r)
        if 'unresolved' in r or not tune:
            break
        error=25-r['final']['power_W']
        if abs(error)<=.025 and duration>=4.8:
            break
        if len(results)>1:
            last=results[-2]
            if abs(drive-last['input_mVpk'])>.001:
                derived=(r['final']['power_W']-last['final']['power_W'])/(drive-last['input_mVpk'])
                if .1<derived<15:
                    slope=derived
        drive+=error/slope
        duration=4.8 if abs(error)<.8 else 2.4
    return dict(selector_V=selector,line=line,drop_V=drop,attempts=results)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('sic','us1g','bav','us1m'):
        parser.add_argument(arg)
    parser.add_argument('--feed-ohm', type=int, choices=(2200,1800), default=2200)
    args=parser.parse_args()
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        run=partial(audio_case,models=(args.sic,args.us1g,args.bav),xml=xml,diode=read_model(args.us1m),
                    screen_resistance=args.feed_ohm)
        start=(9.13,9.19) if args.feed_ohm==2200 else (8.85,8.9)
        with ProcessPoolExecutor(max_workers=4) as pool:
            rows=list(pool.map(run,[(120,.9,start[0]),(220,.9,start[1]),(220,1.1,0.),(120,1.1,100.)]))
    name,checkpoint=('loaded-screen-supply.json','CB-305') if args.feed_ohm==2200 else ('screen-feed-recovery.json','CB-307')
    (SIM/name).write_text(json.dumps(dict(checkpoint=checkpoint,hardware_verified=False,screen_feed_ohm=args.feed_ohm,
        guard_sha256=SHA,guard_cap_F=330e-9,screen_C_F=100e-9,leakage_A=.0001,
        regulator_envelope_V=374.44,early_trip_min_V=398.295,rows=rows),indent=2,allow_nan=False)+'\n')
