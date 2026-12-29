"""Replay 25 W at both low-line settings with the preamp guard and regulator loads."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_loaded_screen_supply import SIM, amp, audio_case, operating_point, read_model, with_terminal_supply

PROBES=('preamp_v','early_stage_v','cutoff_ma','pass_delivery_ma','old_monitor_ma')
SELECTED_FEEDS=(1726,1874)


def attach(deck,diode,screen_feeds,monitor_supply='raw',preload_ohm=None):
    deck=with_terminal_supply(deck,diode,6.)
    old='R35 b_screen pre_feed 680\nBseries pre_feed b_pre V=3+max(0,V(pre_feed)-270.11)'
    assert deck.count(old+'\n')==1
    stage='''Rcuton b_screen cut_i 12.5
Vcuti cut_i post_cut 0
R35 post_cut pre_feed 780
Bseries pre_feed post_reg V=3+max(0,V(pre_feed)-270.11)
Vdeliver post_reg b_pre 0
Rpreload b_pre 0 100k
Rprogram b_pre 0 42400
Rcutdivider b_pre 0 1186200
Bfirstbias post_cut b_pre I=max(0,V(post_cut,b_pre)-18)/149700
Bsecondbias post_cut b_pre I=max(0,V(post_cut,b_pre)-18)/149700
Bpreobs preamp_v 0 V=V(b_pre)
Bearlyobs early_stage_v 0 V=V(b_early)
Bcutobs cutoff_ma 0 V=1000*I(Vcuti)
Bregobs pass_delivery_ma 0 V=1000*I(Vdeliver)'''
    if preload_ohm is not None:
        assert preload_ohm > 0
        stage=stage.replace('Rpreload b_pre 0 100k',f'Rpreload b_pre 0 {preload_ohm:.8g}')
    if monitor_supply=='raw':
        stage+='\nBoldmonitor b_screen 0 I=max(0,V(b_screen)-8.2)/66000'
        stage+='\nBmonobs old_monitor_ma 0 V=1000*max(0,V(b_screen)-8.2)/66000'
    elif monitor_supply=='independent':
        # Minimum ballast resistance and minimum shunt voltage maximize HT loading.
        supply=json.loads((SIM/'preamp-monitor-feed.json').read_text())
        detector=SIM.parents[1]/'component-selection/heater-divider-rating/reset-contract.json'
        old_sense=json.loads(detector.read_text())
        sense_ohm=old_sense['sense_upper_ohm']+old_sense['sense_lower_ohm']
        current=f"max(0,V(b_screen)-{supply['monitor_lower_allocation_V']:g})/{supply['minimum_intact_string_ohm']:g}"
        stage+=f'\nBoldmonitor b_screen 0 I={current}'
        stage+=f'\nBmonobs old_monitor_ma 0 V=1000*{current}'
        stage+=f'\nRoriginalsense b_pre 0 {sense_ohm:.0f}'
    elif monitor_supply=='control':
        stage+='\nBmonobs old_monitor_ma 0 V=0'
    else:
        raise ValueError(f'Unknown monitor supply {monitor_supply}')
    deck=deck.replace(old,stage)
    for label,side,value in zip(('R41','R42'),('A','B'),screen_feeds):
        feed=f'{label} screen_limited EL34_S{side} '
        assert deck.splitlines().count(feed+'1800')==1
        deck=deck.replace(feed+'1800\n',feed+f'{value}\n')
    return deck


def solve(reference,models,xml,diode,monitor_supply='raw'):
    feeds=(reference['feed_A_ohm'],reference['feed_B_ohm'])
    last=reference['attempts'][-1]
    drive=reference.get('initial_drive_mVpk',last['input_mVpk'])
    case=audio_case((reference['selector_V'],reference['line'],drive),models,xml,diode,screen_resistance=1800,
                    fixture=partial(attach,diode=diode,screen_feeds=feeds,monitor_supply=monitor_supply),
                    extra_probes=PROBES,match_power=True)
    for attempt in case['attempts']:
        for window in ('prior','final'):
            if window in attempt:
                x=attempt[window]
                x['screen_resistor_W']=[power*1800/value for power,value in zip(x['screen_resistor_W'],feeds)]
    final=case['attempts'][-1]
    valid='final' in final
    case.update(feed_A_ohm=feeds[0],feed_B_ohm=feeds[1],
                reached_25W=bool(valid and abs(final['final']['power_W']-25)<=.025),
                below_5pct=bool(valid and final['final']['thd_pct']<5))
    case['prior_distortion_pct' if reference['line']==.9 else 'prior_low_line_distortion_pct']=last['final']['thd_pct']
    json.dumps(case,allow_nan=False)
    return case


def refined_point(selector,feeds,drive,models,xml,diode,monitor_supply='raw',line=.9):
    result=operating_point(selector,line,drive,4.8,6.,models,xml,diode,
                           fixture=partial(attach,diode=diode,screen_feeds=feeds,monitor_supply=monitor_supply),
                           case_name='preamp_guard_fine',screen_resistance=1800,
                           extra_probes=PROBES,steps_per_cycle=256)
    result.update(selector_V=selector,screen_feed_ohm=list(feeds),minimum_steps_per_cycle=256)
    for window in ('prior','final'):
        if window in result:
            x=result[window]
            x['screen_resistor_W']=[power*1800/value for power,value in zip(x['screen_resistor_W'],feeds)]
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav','us1m'):
        parser.add_argument(name)
    parser.add_argument('--monitor-supply',choices=('raw','control','independent'),default='raw')
    parser.add_argument('--mains-range',action='store_true',help='Test nominal and high mains with the independently powered detector')
    args=parser.parse_args()
    if args.mains_range and args.monitor_supply!='independent':
        parser.error('--mains-range requires --monitor-supply independent')
    baseline=json.loads((SIM/'screen-feed-tolerance.json').read_text())
    with TemporaryDirectory() as tmp,ProcessPoolExecutor(max_workers=4) as pool:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        job=partial(solve,models=(args.sic,args.us1g,args.bav),xml=xml,diode=read_model(args.us1m),
                    monitor_supply=args.monitor_supply)
        references=baseline['rows']
        if args.mains_range:
            references=[dict(r,line=line,feed_A_ohm=SELECTED_FEEDS[1],feed_B_ohm=SELECTED_FEEDS[1],initial_drive_mVpk=drive)
                        for r in references if min(r['feed_A_ohm'],r['feed_B_ohm'])==1944
                        for line,drive in ((1.,8.3),(1.1,7.9))]
        elif args.monitor_supply=='independent':
            selected=dict(zip((1656,1944),SELECTED_FEEDS,strict=True))
            # Round the 4.1% field limits outward. Keep the old 1944-ohm high
            # corner separately to test whether incoming selection buys margin.
            references=[dict(r,feed_A_ohm=selected[r['feed_A_ohm']],feed_B_ohm=selected[r['feed_B_ohm']])
                        for r in references]+[baseline['rows'][-1]]
        rows=list(pool.map(job,references))
        matched=[r for r in rows if r['reached_25W']]
        admitted=[r for r in matched if args.monitor_supply!='independent' or max(r['feed_A_ohm'],r['feed_B_ohm'])<1944]
        worst=max(admitted,key=lambda r:r['attempts'][-1]['final']['thd_pct'],default=None)
        wide=next((r for r in matched if args.monitor_supply=='independent' and r['feed_A_ohm']==1944),None)
        pending={}
        for name,case in (('selected',worst),('wide',wide)):
            if case is not None:
                pending[name]=pool.submit(refined_point,case['selector_V'],(case['feed_A_ohm'],case['feed_B_ohm']),
                                          case['attempts'][-1]['input_mVpk'],(args.sic,args.us1g,args.bav),xml,
                                          read_model(args.us1m),monitor_supply=args.monitor_supply,line=case['line'])
        refinements={name:future.result() for name,future in pending.items()}
    filename,checkpoint={'raw':('preamp-guard-audio.json','CB-341'),
                         'control':('preamp-control-fed-audio.json','CB-344'),
                         'independent':('preamp-independent-audio.json','CB-345')}[args.monitor_supply]
    if args.mains_range:
        filename,checkpoint='preamp-both-mains-audio.json','CB-347'
    result=dict(checkpoint=checkpoint,hardware_verified=False,rows=rows,refined_critical=refinements.get('selected'),
        monitor_supply=args.monitor_supply,
        model_hashes={name:sha256(Path(getattr(args,name)).read_bytes()).hexdigest() for name in ('sic','us1g','bav','us1m')},
        scope='Six-tube clean channel, 1 kHz, 8 ohms, installed cutoff conducting at 12.5 ohms. Includes 100 + '
              '680 ohms in the main feed, the two floating 149.7k bias feeds, 100k preload, regulator '
              'programming current and the 1.1862M sense divider. The raw trial uses the earlier 66k feed. '
              'The control trial assigns its load to auxiliary 24 V. The independent trial restores the '
              'original 1.1861M monitor sensing load and uses the low limit of three 27k raw feed resistors. '
              'The 267.11 V series control is an operating port. Verify positive current and actual regulator '
              'waveforms independently. The separate 24 V control source is upstream of the HT contactors.')
    if args.monitor_supply=='independent':
        result['refined_original_screen_limit']=refinements.get('wide')
    (SIM/filename).write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
