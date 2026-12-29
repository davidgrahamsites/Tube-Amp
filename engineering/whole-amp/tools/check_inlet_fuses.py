"""Compare the two startup events with mode-specific Littelfuse 215 cartridges."""
import argparse
import json
from math import sqrt

from check_primary_make import AMP, read_model, run


FUSES = (
    ('0215002.MXP',2.,11.680,.190,2.5), ('021502.5MXP',2.5,22.290,.180,2.5),
    ('02153.15MXP',3.15,43.255,.140,4.), ('0215004.MXP',4.,46.960,.100,4.),
    ('0215005.MXP',5.,66.095,.100,4.), ('021506.3MXP',6.3,128.750,.100,4.))
PULSE_FACTOR = .29
KEYS = ('nominal_V','phase_deg','remanence_fraction','knee','saturated_L_fraction','ht_bypass_weld')
SIM = AMP/'simulation'
AUX = AMP/'aux-supply/results'


def load(path):
    return json.loads(path.read_text())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('us1m')
    model=read_model(parser.parse_args().us1m)
    t1=load(SIM/'primary-make.json')['rows']
    t2=load(AUX/'aux-primary-surge.json')
    warm=load(SIM/'loaded-trip-response.json')['rows']
    aux_load=load(AUX/'trench-bridge-feed.json')['scenarios']
    half=max(r['winding_rms_A'] for s in aux_load for r in s['rows'])
    modes=[]
    for nominal,primary,hz in ((120,115,60),(220,230,50)):
        refined=[]
        for weld in (False,True):
            group=[r for r in t1 if r['nominal_V']==nominal and r['ht_bypass_weld']==weld]
            coarse=max(group,key=lambda r:r['first_100ms_i2t_A2s'])
            fine=run((*[coarse[k] for k in KEYS],model),5e-6)
            assert abs(fine['first_100ms_i2t_A2s']/coarse['first_100ms_i2t_A2s']-1)<.01
            refined.append(dict(coarse=coarse,fine=fine))
        normal=max(r['first_100ms_i2t_A2s'] for r in refined[0].values())
        aux=[r for r in t2['rows']+t2['refined'] if r['frequency_Hz']==hz]
        bank=max(r['primary_capacitor_100ms_A2s'] for r in aux)
        combined=normal+bank
        overlap=(sqrt(normal)+sqrt(bank))**2
        candidates=[]
        for part,amps,melting,drop,max_loss in FUSES:
            budget=melting*PULSE_FACTOR
            candidates.append(dict(part=part,rating_A=amps,nominal_melting_A2s=melting,
                example_budget_A2s=budget,margin_T1_alone_A2s=budget-normal,
                margin_disjoint_known_A2s=budget-combined,margin_coincident_bound_A2s=budget-overlap,
                max_loss_at_rated_W=amps*drop,published_max_loss_at_1p5_rated_W=max_loss))
        modes.append(dict(selector_V=nominal,frequency_Hz=hz,refined_energy_cases=refined,
            T1_rated_low_line_Arms=next(r['trace']['primary_final_A'] for r in warm if r['nominal_V']==nominal and r['case']=='rated'),
            T1_overdrive_high_line_Arms=next(r['trace']['primary_final_A'] for r in warm if r['nominal_V']==nominal and r['case']=='sustain'),
            T2_half_screen_Arms=half,T2_reflected_load_screen_Arms=2*half*15*(1+.09*1.25)/primary,
            T2_bank_A2s=bank,T2_bank_peak_A=max(r['primary_capacitor_peak_A'] for r in aux),
            known_disjoint_100ms_A2s=combined,known_coincident_norm_bound_A2s=overlap,candidates=candidates))
    (SIM/'inlet-fuse-screen.json').write_text(json.dumps(dict(checkpoint='CB-313',hardware_verified=False,
        curve='Littelfuse 215 series, 250 VAC; nominal melting I²t at 10 × rated current.',
        comparison='10,000 cold starts for comparison. The Fuseology chart gives 29% and needs 10 s between cooled events. Treat the startup sequence as one event. Only two 100 ms components are known here.',
        unknown='T1 core fit, toroid magnetizing current, complete startup duration and overlap, RS-35-24 pulse duration/maximum, inlet fault current, wiring clearing duty and hot holder.',
        modes=modes),indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
