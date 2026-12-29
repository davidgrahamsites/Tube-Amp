"""Compare selector fuse candidates to specified opening times and Hammond copper."""
from hashlib import sha256
import json
from pathlib import Path

from check_main_winding_supply import WINDINGS

SIM = Path(__file__).resolve().parents[1] / 'simulation'
FUSE_SHEET = 'https://www.littelfuse.com/assetdocs/littelfuse_fuse_215_datasheet.pdf?assetguid=990f7193-d9a2-48e4-b760-2b43514249cf'


def fault_branch(selector, fraction, copper_factor):
    winding = WINDINGS['372JX']
    if selector == 120:
        primary = winding.pri1_ohm*winding.pri2_ohm/(winding.pri1_ohm+winding.pri2_ohm)
    else:
        # Nominal 110 V taps of each winding in series. DCR of these taps is an estimate.
        primary = (winding.pri1_ohm+winding.pri2_ohm)*110/120
    nominal_secondary = 2*winding.ht_half_noload_V*fraction
    turns = selector/nominal_secondary
    secondary = winding.ht_full_ohm*fraction
    impedance = copper_factor*(primary+turns**2*secondary)
    current = .90*selector/impedance
    return dict(shorted_fraction=fraction, copper_R_factor=copper_factor,
                primary_DCR_20C_ohm=primary, secondary_DCR_20C_ohm=secondary,
                turns_primary_to_secondary=turns, resistance_at_primary_ohm=impedance,
                primary_load_current_Arms=current, secondary_current_Arms=turns*current)


def main():
    names = ('inlet-fuse-screen.json','control-supply-total.json','control-supply-inrush.json')
    cartridges, loaded, pulse = [json.loads((SIM/name).read_text()) for name in names]
    rows = []
    for mode, controls in zip(cartridges['modes'],loaded['inlet'],strict=True):
        selector = mode['selector_V']
        assert selector == controls['selector_V']
        for size in ((6.3,) if selector == 120 else (3.15,4.)):
            fuse = next(p for p in mode['candidates'] if p['rating_A']==size)
            extra = next(p for p in controls['unknown_input_pulse_trials'] if p['rating_A']==size)
            low = .9*selector
            points = [dict(multiple=k, current_A=k*size, total_loop_at_low_line_ohm=low/(k*size),
                           minimum_opening_s=tmin, maximum_opening_s=tmax)
                      for k,tmin,tmax in ((1.5,3600,None),(2.1,None,1800),(2.75,.75,80),
                                          (4,.095 if size<=3.15 else .150,5),(10,.010,.150))]
            branches = [fault_branch(selector,f,r) for f in (.5,1.) for r in (1.,1.30)]
            for branch in branches:
                branch['fuse_multiple_from_T1_branch']=branch['primary_load_current_Arms']/size
            at_230 = next((p for p in pulse['comparison_at_220_setting']
                           if p['rating_A']==size and selector==220),None)
            rows.append(dict(selector_V=selector, lower_line_V=low, rated_A=size, part=fuse['part'],
                             opening=points, breaking_current_candidate_Arms=1500,
                             min_total_primary_loop_ohm_for_1500A_at_high_line=1.1*selector/1500,
                             fuse_max_W_at_rated_current=fuse['max_loss_at_rated_W'],
                             fuse_max_W_at_1p5_rated=fuse['published_max_loss_at_1p5_rated_W'],
                             cold_start_comparison_budget_A2s=fuse['example_budget_A2s'],
                             additional_early_pulse_allowance_A2s=extra['max_additional_norm_squared_A2s'],
                             known_current_components_Arms=controls['sum_known_current_components_A'],
                             scaled_230V_shape_margin_A2s=at_230['scaled_45A_shape']['remaining_A2s']
                             if at_230 else None, winding_faults=branches))
    assert all(r['fuse_max_W_at_rated_current'] < 1. for r in rows)
    assert all(max(b['fuse_multiple_from_T1_branch'] for b in r['winding_faults'])<10 for r in rows)
    assert [r['part'] for r in rows]==['021506.3MXP','02153.15MXP','0215004.MXP']
    result=dict(checkpoint='CB-359', hardware_verified=False, rows=rows,
                input_sha256={name:sha256((SIM/name).read_bytes()).hexdigest() for name in names},
                sources=[FUSE_SHEET,'https://www.schurter.com/en/datasheet/typ_FUL.pdf',
                         'https://www.hammfg.com/files/parts/pdf/372JX.pdf',pulse['source']],
                scope='Specified opening times apply at stated constant currents under manufacturer test conditions. '
                      'The winding examples are isolated bolted AC secondary shorts. They omit source impedance, '
                      'leakage reactance, magnetizing current, parallel inlet loads, rectifier conduction, and '
                      'the action of other protections. Neither winding withstand, total clearing energy, an '
                      'installation fault level nor the complete startup waveform has been established.')
    (SIM/'inlet-fault-coordination.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
