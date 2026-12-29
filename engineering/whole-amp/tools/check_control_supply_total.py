"""Combine all 24 V loads and compare the original and 50 W control supplies."""
import json
from math import sqrt

from check_preamp_local_cut import SIM


def read(name):
    return json.loads((SIM/name).read_text())


def main():
    base=read('../aux-supply/results/primary-coil-budget.json')
    optical=read('return-contact-drive.json')['dc']['additional_source_W']
    suppressor=read('primary-clamp-delay.json')['led_assumed_A_each']
    screen=read('screen-guard-drive.json')['maximum_feed_A']
    cutoff=read('preamp-cut-driver.json')['allocated_added_24V_A']
    rows=[]
    for start in base['rows']:
        rail=start['rail_V']
        contacts=start['energized']
        # Both mirror paths are already in the original row. The suppressor
        # LEDs belong to the contactors; the dry audio optocouplers are separate.
        extra=optical+rail*(contacts*suppressor+screen+cutoff)
        rows.append(dict(rail_V=rail,energized_contactors=contacts,base_W=start['power_W'],
                         audio_optical_W=optical,coil_accessories_W=rail*contacts*suppressor,
                         screen_guard_W=rail*screen,preamp_guard_W=rail*cutoff,
                         total_W=start['power_W']+extra,total_A=start['current_A']+extra/rail))
    power=max(row['total_W'] for row in rows)
    current=max(row['total_A'] for row in rows)
    ratings=[]
    for part,watts,amps in (('RS-35-24',36.,1.5),('LRS-50-24',52.8,2.2)):
        # Both manufacturer's horizontal 70 C curves reach 60%. The earlier
        # project screen leaves extra room by using 50%, then retaining 20%.
        for fraction in (.5,.6):
            ratings.append(dict(part=part,thermal_fraction=fraction,additional_fraction=.8,
                budget_W=watts*fraction*.8,budget_A=amps*fraction*.8,
                remaining_W=watts*fraction*.8-power,remaining_A=amps*fraction*.8-current))
    assert ratings[0]['remaining_W']<0<ratings[1]['remaining_W']
    assert all(x['remaining_W']>6 and x['remaining_A']>.25 for x in ratings[2:])
    selectors=read('mains-selector-part.json')['load_screen']
    modes=read('inlet-fuse-screen.json')['modes']
    inlet=[]
    for selector,mode in zip(selectors,modes,strict=True):
        setting=selector['setting_V']
        assert setting==mode['selector_V']
        supply_typical=.95 if setting==120 else .56
        t1,t2=selector['T1_A'],selector['T2_load_component_A']
        total=t1+t2+supply_typical
        r=selector['inferred_per_pole_ohm']
        # At manual switch-on the LRS and auxiliary T2 start together. T1 is
        # interlocked until the control supply is ready. Budget an arbitrary
        # pulse-shape norm, never infer I-squared-time from a quoted peak.
        fuse_trials=[]
        for part in mode['candidates']:
            budget=part['example_budget_A2s']
            early=mode['T2_bank_A2s']
            later=mode['known_disjoint_100ms_A2s']-early
            allowance=budget-later
            fits=allowance>=early
            permissible=(sqrt(allowance)-sqrt(early))**2 if fits else 0.
            fuse_trials.append(dict(part=part['part'],rating_A=part['rating_A'],
                                   accepts_known_disjoint_events=fits,
                                   max_additional_norm_squared_A2s=permissible))
        inlet.append(dict(selector_V=setting,control_typical_AC_A=supply_typical,
            sum_known_current_components_A=total,estimated_selector_loss_W=r*(2*total**2+3*t1**2+2*t2**2),
            unknown_input_pulse_trials=fuse_trials))
    report=dict(checkpoint='CB-339',hardware_verified=False,rows=rows,maximum_W=power,maximum_A=current,
        budgets=ratings,inlet=inlet,prototype_candidate='LRS-50-24',
        mechanics=dict(old_size_mm=[99,82,36],new_size_mm=[99,82,30],drawing_tolerance_mm=1,
                       bottom_M3_pitch_mm=55,bottom_hole_offset_from_terminal_end_mm=20.5,
                       bottom_hole_offset_from_side_mm=40.5,old_bottom_thread_depth_mm=4,
                       new_bottom_thread_depth_mm=3,side_pitch_mm=74,old_side_start_mm=18,new_side_start_mm=10),
        original_AC=dict(working_V=[88,264],typical_cold_peak_A_at_230V=36,typical_full_load_AC_A=[.8,.55]),
        candidate_AC=dict(working_V=[85,264],working_Hz=[47,63],typical_cold_peak_A_at_230V=45,
                          full_load_setup_ms_115V_230V=[2000,1000],typical_full_load_hold_ms_115V_230V=[12,30]),
        sources=['https://www.meanwell.com/Upload/PDF/RS-35/RS-35-SPEC.PDF',
                 'https://www.meanwell.com/Upload/PDF/LRS-50/LRS-50-SPEC.PDF'],
        scope='Coincident assigned DC loads with both mirror paths and 80% buck efficiency. The 10 mA per '
              'suppressor and 8 mA guard are design allocations. Use a common pre-energization interlock. '
              'The fuse comparison combines two sampled 100 ms windows with no cooling credit. It omits toroid '
              'magnetization and further currents and does not qualify an inlet fuse. Mechanical dimensions '
              'are manufacturer drawing data; cooling, harness and populated fit remain prototype checks.')
    (SIM/'control-supply-total.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
