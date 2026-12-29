"""CB-506. Warm 198 V/50 Hz rated Mable return with the revised full-rail reservoir."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import numpy as np

import check_mable_hot_rating as hot
import check_mable_rated_speaker as amp
import check_mable_playing_rating as rating
import check_preamp_start_pass as regulator
from check_output_copper_drive import audio
from return_pedal_reference import fixture_hash

SIM = amp.SIM
OUT = SIM/'mable-parallel-rated-speaker.json'
CONTROL = SIM/'mable-hot-rated-speaker.json'
CAP_PART = SIM.parents[1]/'component-selection/current-build/full-rail-capacitor-samples.json'
INPUTS = (CONTROL, SIM/'parallel-reservoir-start.json', SIM/'preamp-start-pass.json',
          regulator.HD/'series-contract.json', regulator.HD/'detector-contract.json',
          regulator.HD/'sources/ATL431A_TRANS.LIB', CAP_PART)
BANK_PROBES = ('cb506_rect','cb506_front','cb506_preload',
               'cb506_regdiff','cb506_stage','cb506_pass','cb506_guard','b_screen')
MEASURE = ('Vmeasure aftercut port 0', 'Xpre port pre PREPASS')


def change(deck, original, new):
    if deck.splitlines().count(original) != 1:
        raise ValueError('Expected one original card: '+original)
    return deck.replace(original+'\n',new+'\n',1)


def assemble(files):
    deck, _ = hot.networks(files)
    prior = amp.read(CONTROL)
    assert fixture_hash(deck) == prior['mable_with_common_changes_deck_sha256']
    return install_parallel_supply(deck), prior


def install_parallel_supply(deck):
    """Fit the running CB-481/482 supply on an already selected hot Mable audio deck."""
    target = amp.read(regulator.HD/'series-contract.json')['sensitivity'][0]
    assert target == {'vto1':-3.5,'vto2':-3.5,'source_ohm':680}
    deck = change(deck,'Ibank b_main 0 0.008799992797691548',
                  '* Obsolete PA340 and its high-voltage rail loads removed for the LV Mable driver.')
    # CB-481 leakage sensitivity uses the five-minute 600 V limit as a linear
    # per-can path. Keep it separate from ripple current and the 440 kΩ bleed.
    leakage_600_A = amp.read(SIM/'parallel-reservoir-start.json')['can_leakage_reference_A']
    assert abs(leakage_600_A-3*np.sqrt(56*600)*1e-6)<1e-12
    cap_leak_R = 600/leakage_600_A
    # Give the CB-482 factory precisely the six legacy branch identifiers that it removes.
    renames = {'Bfirstbias':'Bbias1', 'Bsecondbias':'Bbias2', 'Bseries':'Bpass','Vdeliver':'Dpass'}
    for old, new in renames.items():
        line = amp.one_line(deck,old+' ')
        deck = change(deck,line,new+' '+line.split(' ',1)[1])
    deck = change(deck,amp.one_line(deck,'Bregobs '),'* Former synthetic delivery readout removed')
    deck = regulator.install(deck,680,(-3.5,-3.5),0,1,'both')
    for old,new in zip(MEASURE,('Vmeasure post_cut cb506_port 0','Xpre cb506_port b_pre PREPASS')):
        deck = change(deck,old,new)
    # CB-481's staged feed with both contacts closed. The 100 and 680 Ω preamp
    # pass resistors are separate and live downstream of the preamp cutoff.
    deck = change(deck,'D4 da b_main hvrect','D4 da cb506_rect_out hvrect')
    deck = change(deck,'D6 db b_main hvrect','D6 db cb506_rect_out hvrect')
    deck = change(deck,'C29 b_main mid 220u','C29 b_main 0 56u')
    deck = change(deck,'C30 mid 0 220u','C30 b_main 0 56u')
    assert all(x in deck.splitlines() for x in ('R501 b_main mid 220k','R502 mid 0 220k',
        'Rcuton b_screen cut_i 12.5','RF IN D 100','RS S REGIN 680','Rpreload b_pre 0 96900'))
    extra = """Vcharge cb506_rect_out charge 0
Rstart charge b_main 680
Rclose1 charge cb506_stage1 0.5
Rstage1 cb506_stage1 b_main 180
Rclose2 charge b_main 0.5
Dcutbody post_cut b_screen cb506_body
.model cb506_body D(Is=1n Rs=.5)
Bcutdark b_screen post_cut I=.0001*tanh(v(b_screen,post_cut)/.5)
Ccutpar b_screen post_cut 1n
Brect cb506_rect 0 V=I(Vcharge)
Bcontact cb506_front 0 V=V(charge,b_main)
Bload cb506_preload 0 V=V(b_pre)/96900
Bstage cb506_stage 0 V=I(Vmeasure)
"""
    # Monitor internal nodes through local subcircuit output pins. This preserves
    # ngspice's hierarchy (flat B-source expressions cannot name xpre.regin).
    deck = change(deck,'Xpre cb506_port b_pre PREPASS','Xpre cb506_port b_pre cb506_regdiff cb506_pass PREPASS')
    deck = change(deck,'.subckt PREPASS IN OUT','.subckt PREPASS IN OUT VDIFF IPA')
    deck = change(deck,'.ends PREPASS','Bdiff VDIFF 0 V=V(REGIN,OUT)\nBsourcecurrent IPA 0 V=V(S,REGIN)/680\n.ends PREPASS')
    # The rated parent already carries the original screen-to-main US1M guard.
    assert deck.splitlines().count('Vcatch b_screen guard 0') == 1
    assert deck.splitlines().count('Dcatch guard b_main DI_US1M') == 1
    extra += f'RleakcanA b_main 0 {cap_leak_R:.12g}\nRleakcanB b_main 0 {cap_leak_R:.12g}\n'
    extra += 'Bguard cb506_guard 0 V=I(Vcatch)'
    deck = change(deck,'.end',extra+'\n.end')
    return deck


def evolve(deck,drive,seed,end,steps,preview=False, *, winding_sensor=rating.steady_winding_sensor):
    driven = amp.warm_source(hot.hot.driven_deck(deck,drive),seed)
    # Mid is now a bleed-resistor junction without an energy-storage element.
    ic = amp.one_line(driven,'.ic ')
    mids = [w for w in ic.split() if w.startswith('v(mid)=')]
    assert len(mids)==1
    driven = change(driven,ic,ic.replace(' '+mids[0],''))
    nodes = tuple(dict.fromkeys(amp.NODES+amp.SLOW_NODES+rating.PROBES+BANK_PROBES))
    t,w = amp.run_transient(driven,nodes,end,steps,min(end,.405))
    if preview:
        print('Preview solved',t[-1], {n:float(w[n][-1]) for n in ('b_main','b_pre','cb506_regdiff','cb506_stage','cb506_rect')})
        return
    windows = []
    for lag in (.3,.2,.1,0):
        final = end-lag
        grid=final+(np.arange(25600)/256-100)*.001
        speaker=np.interp(grid,t,w['speaker'])
        # Use original adaptive-solver vertices on the exact 100 ms interval.
        # Integrate each linear segment and its square analytically. Avoid
        # under-reading the narrow capacitor and rectifier charging pulses.
        times=np.r_[final-.1,t[(t>final-.1)&(t<final)],final]
        if np.any(np.diff(times)<=0):
            raise ValueError('The stored adaptive time vector must increase through the measurement window')
        diff=np.diff(times)
        def fit(key):
            values=np.interp(times,t,w[key])
            a,b=values[:-1],values[1:]
            mean=float(np.sum(diff*(a+b)/2)/.1)
            square=float(np.sum(diff*(a*a+a*b+b*b)/3)/.1)
            return {'mean':mean,'rms':float(np.sqrt(square)),'AC_rms':float(np.sqrt(max(0,square-mean**2))),
                    'min':float(values.min()),'max':float(values.max())}
        bank = {key:fit(key) for key in BANK_PROBES+('b_main','b_pre','b_early','href','htct') if key in w}
        vmain=np.interp(times,t,w['b_main'])
        cap_i=56e-6*np.diff(vmain)/diff
        mean=float(np.average(cap_i,weights=diff))
        rms=float(np.sqrt(np.average(cap_i**2,weights=diff)))
        bank['equal_56uF_each_A']={'mean':mean,'rms':rms,'AC_rms':float(np.sqrt(rms*rms-mean*mean)),
                                   'min':float(min(cap_i)),'max':float(max(cap_i))}
        sections = {}
        for part, a,b,card in [('bias_tap','s_t','bias_tap','Rt'),('outer_HT_A','s_a','hv_a','Ra'),
                               ('HT_B','s_b','hv_b','Rb')]:
            line=amp.one_line(driven,card+' ')
            _,start_node,end_node,value=line.split()
            assert (start_node,end_node)==(a,b)
            resistance=float(value)
            v=np.interp(times,t,w[a]-w[b])/resistance
            sections[part]=float(np.sqrt(np.sum(diff*(v[:-1]**2+v[:-1]*v[1:]+v[1:]**2)/3)/.1))
        windows.append({'end_s':final,**audio(speaker),'total_AC_W':float(speaker.var())/8,
                        'bank_and_pass':bank,'winding_rms_A':sections})
    return {'input_mVpk':drive,'duration_s':end,'steps_per_cycle':steps,'applied_deck_sha256':fixture_hash(driven),
            'initial_slow_nodes_V':seed,'final_slow_nodes_V':{n:float(w[n][-1]) for n in amp.SLOW_NODES},
            'last_four_100ms':windows,'steady_winding_sensor':winding_sensor(t,w,end)}


def obtain(deck, drive, seed, end, steps, folder):
    key = sha256(json.dumps([fixture_hash(deck),drive,seed,end,steps,'cb506-v1'],sort_keys=True).encode()).hexdigest()
    path = folder/(key+'.json')
    if path.exists():
        saved=amp.read(path)
        assert saved['key']==key
        return saved['record']
    print(f'Starting {drive:.8f} mV at {steps} steps/cycle for {end:.2f} s',flush=True)
    result=evolve(deck,drive,seed,end,steps)
    tmp=path.with_suffix('.partial')
    tmp.write_text(json.dumps({'key':key,'record':result},allow_nan=False))
    tmp.replace(path)
    print(f'Finished {drive:.8f} mV / {steps}:',[(round(r['power_W'],6),round(r['distortion_pct'],6)) for r in result['last_four_100ms']],flush=True)
    return result


def write_report(deck, old, fixed, coarse, fine, files, others=()):
    final, previous = fine['last_four_100ms'][-1],fine['last_four_100ms'][-2]
    compare = coarse['last_four_100ms'][-1]
    power_error = abs(final['power_W']-25)
    step_change = final['power_W']-compare['power_W']
    block_change = final['power_W']-previous['power_W']
    uncertainty = power_error+abs(step_change)+abs(block_change)
    slow = max(r['steady_winding_sensor']['highest_slow_A'] for r in (fine,coarse))
    fast = max(r['steady_winding_sensor']['highest_fast_A'] for r in (fine,coarse))
    assert all(r['steady_winding_sensor']['slow_limit_A']==.275 and
               r['steady_winding_sensor']['fast_limit_A']==.450 for r in (fine,coarse))
    v = final['bank_and_pass']
    can = v['equal_56uF_each_A']
    part = amp.read(CAP_PART)
    sample, = [r for r in part['candidates'] if r['mpn']=='600MXH56MEFCSN22X35']
    rating_100Hz = sample['rated_ripple_A_rms_at_105C_100_and_120Hz']
    mixed_limit = rating_100Hz*part['rubycon_frequency_multipliers']['50_or_60Hz']
    whole_bank = 2*can['AC_rms']
    worst_ac = max(2*r['last_four_100ms'][-1]['bank_and_pass']['equal_56uF_each_A']['AC_rms'] for r in (coarse,fine))
    rc = 600/amp.read(SIM/'parallel-reservoir-start.json')['can_leakage_reference_A']
    contact_resistance = 1/(1/680 + 1/180.5 + 1/.5)
    # The same current passes through the independent Vcharge meter and the
    # three passive paths between CHARGE and B_MAIN. Compare both readouts.
    charging_error = max(abs(w['bank_and_pass']['cb506_front'][k]/contact_resistance -
                             w['bank_and_pass']['cb506_rect'][k])
                         for r in (fixed,coarse,fine) for w in r['last_four_100ms']
                         for k in ('mean','rms','max'))
    if charging_error > 5e-7:
        raise ValueError(f'Check charging-path current balance: {charging_error:g} A')
    runs = [fixed,*others,coarse,fine]
    result = {
        'checkpoint':'CB-506','hardware_verified':False,
        'question':'Does the nominal parallel plate bank support a 25 W, 1 kHz tone into 8 Ω at 198 Vrms / 50 Hz with the Mable return, loaded split preamp regulator and its running supply resistances?',
        'configuration':{'base_sha256':old['mable_with_common_changes_deck_sha256'],
            'integrated_deck_before_drive_and_warm_state_sha256':fixture_hash(deck),
            'line_selector_V':220, 'line_Vrms':198,'line_Hz':50,'load_ohm':8,'tone_Hz':1000,
            'starting_drive_mVpk':fixed['input_mVpk'],'final_drive_mVpk':fine['input_mVpk'],
            'effects_return': 'Normalled one-stage Mable return, fixed 4.99 kΩ plus calibrated 2861.109 Ω trimmer. The 20 dB bridge is modeled by 7.5 V ± 5 × signal leg sources (nominal 15 V bus). The TLV filter uses ideal +15 V. The other audio stages use ideal ±15 V. No bridge operating current is drawn from B_MAIN in this model. The actual bridge supply and its mains demand are outside this HT test. Removed the former PA340 HT overhead and playing load (8.799993 mA total).',
            'output': '21 kΩ bias trim; hot output transformer copper at 1.2358 times the drawing resistances; original fitted 8 Ω magnetics, 4 Ω feedback tap and 24 × 100 kΩ trial heater reference.',
            'rectifier': 'CB-505 copper and four HT rectifiers retained. CB-481 running start network is 680 Ω, (0.5+180) Ω and 0.5 Ω in parallel between the rectifier common node and B_MAIN, or approximately 0.498 Ω. Both bypass contacts have already closed.',
            'reservoir':'Two nominal 56 µF capacitors from B_MAIN to the HT return. Keep the 220 kΩ + 220 kΩ bleed. Its junction has no capacitor connection. Both 600 V cans carry the whole rail. CB-481 assigned zero ESR and ESL. Nominal identical parts and connections split displacement current equally.',
            'intrinsic_leakage':{'datasheet_reference':'Rubycon MXH, after five minutes at 20 °C: I ≤ 3√(C × V) µA per can with C in µF and rated V in volts. At 600 V, 0.550 mA per 56 µF can, 1.100 mA for two. The simulated resistor gives less current at the lower operating voltage.', 'per_can_R_ohm':rc,'bound_model_each_A_at_600V':600/rc,'model_each_A_at_measured_mean':v['b_main']['mean']/rc,
                'intent':'CB-481 uses the five-minute rated-voltage room-temperature leakage limit as the slope of a resistor. This is an identified sensitivity. It is not a guaranteed hot leakage law.'},
            'preamp': '12.5 Ω closed cutoff with its 1 nF parasitic, body diode and leakage; CB-482 two independently referenced 149.7 kΩ gate feeds, 100 Ω drain feed and 680 Ω source resistor; two nominal −3.5 V threshold depletion transistors, TI ATL431A reference models and behavioral LM317 with dropout, 200 mA ceiling and 200 Ω / 42.2 kΩ programming. Retained separate 96.9 kΩ preload, 1.1861/1.1862 MΩ sense paths, screen loads, original 50 µF screen/preamp filter cards and the screen-to-bank US1M guard. Warm tubes and audio loads are active.',
            'isolation':'Several parts of the new power supply differ from CB-505. A numerical change between those records cannot all be assigned to C29 and C30.'},
        'decision':{'fundamental_W':final['power_W'],'THD_H2_to_H10_pct':final['distortion_pct'],
            'total_AC_W':final['total_AC_W'],'input_change_from_CB505_percent':100*(fine['input_mVpk']/fixed['input_mVpk']-1),
            'absolute_error_from_25_W':power_error,'fine_minus_coarse_W':step_change,'last_minus_previous_100ms_W':block_change,
            'sum_observed_power_errors_W':uncertainty,'power_within_window_including_observed_changes':uncertainty<=.025,
            'distortion_below_5pct_both_steps':max(final['distortion_pct'],compare['distortion_pct'],previous['distortion_pct'])<5,
            'max_calibrated_slow_A':slow,'slow_margin_to_0p275_A':.275-slow,'max_calibrated_fast_A':fast,
            'fast_margin_to_0p450_A':.45-fast,'both_steady_current_margins_positive':slow<.275 and fast<.45},
        'playing_bank':{'B_MAIN_mean_V':v['b_main']['mean'],'B_MAIN_min_V':v['b_main']['min'],
            'B_MAIN_max_V':v['b_main']['max'],'B_MAIN_ripple_pp_V':v['b_main']['max']-v['b_main']['min'],
            'running_charge_resistance_ohm':contact_resistance,'max_independent_charge_readout_error_A':charging_error,
            'CB506_rectifier_mean_A':v['cb506_rect']['mean'],'rectifier_peak_A':v['cb506_rect']['max'],
            'rectifier_rms_A':v['cb506_rect']['rms'],'average_charge_per_rectified_pulse_mC':10*v['cb506_rect']['mean'],
            'CT_rms_A':v['htct']['rms']/.1,'winding_section_rms_A':final['winding_rms_A'],
            'bank_AC_ripple_rms_A':whole_bank,'each_nominal_AC_ripple_rms_A':can['AC_rms'],
            'each_nominal_charge_peak_A':can['max'],'each_nominal_discharge_peak_A':-can['min'],
            'equal_split_coarse_minus_fine_A':compare['bank_and_pass']['equal_56uF_each_A']['AC_rms']-can['AC_rms'],
            'rectifier_vs_winding':'Center-tap RMS combines nonoverlapping positive/negative half-wave loading; the two HT winding section RMS readings are distinct from peak rectifier current.',
            'rubycon_100_120Hz_105C_each_A':rating_100Hz,'conservative_from_50Hz_each_A':mixed_limit,
            'max_charge_peak_at_either_step_A':max(r['last_four_100ms'][-1]['bank_and_pass']['cb506_rect']['max'] for r in (coarse,fine)),
            'largest_total_bank_at_either_step_A':worst_ac,'one_can_margin_if_it_carried_total_A':mixed_limit-worst_ac,
            'bleed_string_mean_A':v['b_main']['mean']/440000,'regulator_input_output_V':v['cb506_regdiff'],
            'regulated_B_PRE_V':v['b_pre'],'pass_input_A':v['cb506_stage'],'pass_source_resistor_A':v['cb506_pass'],
            'meaning':'RMS uses actual adaptive time intervals over five 50 Hz cycles. C·dV/dt yields equal nominal current in each ideal 56 µF capacitor. Compare with the 105 °C 650 mA per-can rating at 100/120 Hz. The lower 0.8 frequency multiplier gives 520 mA per can for the modeled spectrum at or above 50 Hz. Assigning the entire net AC ripple to one can screens unequal sharing; measured individual currents, impedance, wiring, case temperature, thermal endurance, saturation and cold-start stress remain open.'},
        'timing':'Initial state is the verified CB-505 final 50 Hz rail phase. B_MAIN remains energized; discard the former capacitor midpoint initial condition. Input rises over 4 ms to play. Compare late 100 ms blocks and the final input at paired maximum solver steps. The one-second winding monitor uses a periodic final 100 ms. This covers steady playing separately from the cold-start and trip histories.',
        'units':'For bank_and_pass, b_main, b_pre, b_early, b_screen, href, htct, cb506_front and cb506_regdiff are volts. cb506_rect, cb506_stage, cb506_pass, cb506_guard, cb506_preload and equal_56uF_each_A are amperes. HT winding currents and both calibrated detector readings are amperes.',
        'rubycon_source':sample['source'],'source_sha256':{p.name:hot.digest(p) for p in INPUTS},
        'factory_sha256':{p.name:hot.digest(p) for p in (Path(__file__),Path(hot.__file__),Path(amp.__file__),
                            Path(regulator.__file__),Path(regulator.hd7.__file__),
                            Path(regulator.hd7.p.__file__),regulator.HD/'tools/detector_candidate.py',Path(rating.__file__))},
        'vendor_sha256':{s:hot.digest(Path(p)) for s,p in zip(('SiC','US1G','BAV199','US1M','TLV9152'),files)},
        'runs':runs}
    OUT.write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    print(result['decision'],flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('models',nargs=5,help='SiC, US1G, BAV199, US1M, TLV9152')
    parser.add_argument('--cache',type=Path,default=Path(tempfile.gettempdir())/'renegade-cb506')
    parser.add_argument('--stage',choices=('fixed','selected','report'),default='report')
    parser.add_argument('--drive-mVpk',type=float,help='Verified external level for the selected run')
    parser.add_argument('--steps',type=int,default=128)
    args=parser.parse_args()
    deck,old=assemble(tuple(args.models))
    args.cache.mkdir(exist_ok=True)
    old_fine=old['runs'][-1]
    drive=old['decision']['input_mVpk']
    seed=old_fine['final_slow_nodes_V']
    fixed=obtain(deck,drive,seed,.9,128,args.cache)
    if args.stage=='fixed':
        return
    target=args.drive_mVpk
    if target is None:
        p=fixed['last_four_100ms'][-1]['power_W']
        target=drive if abs(p-25)<.012 else drive+(25-p)/2.9
    start=fixed['final_slow_nodes_V']
    if args.stage=='selected':
        obtain(deck,target,start,.9,args.steps,args.cache)
        return
    attempts=[]
    previous=fixed
    for iteration in range(3):
        with ProcessPoolExecutor(max_workers=2) as pool:
            jobs=[pool.submit(obtain,deck,target,start,.9,n,args.cache) for n in (128,256)]
            coarse,fine=[job.result() for job in jobs]
        last=fine['last_four_100ms'][-1]['power_W']
        rough=coarse['last_four_100ms'][-1]['power_W']
        prior=fine['last_four_100ms'][-2]['power_W']
        if abs(last-25)+abs(last-rough)+abs(last-prior)<=.025 or iteration==2:
            break
        delta=target-previous['input_mVpk']
        slope=2.9 if abs(delta)<1e-7 else (rough-previous['last_four_100ms'][-1]['power_W'])/delta
        if not .3 < slope < 15:
            raise ValueError(f'Unusable local slope {slope}; inspect the completed runs')
        previous=coarse
        attempts.extend((coarse,fine))
        target+=(25-last)/slope
    write_report(deck,old,fixed,coarse,fine,args.models,attempts)


if __name__ == '__main__':
    main()
