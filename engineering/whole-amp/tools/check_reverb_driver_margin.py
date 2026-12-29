"""Check a higher-voltage latched K3 driver against cold coil load and hot pickup."""
from itertools import product
import json
from math import log

from check_reverb_coil_release import CONTROL_SPEC, SIM

PART='onsemi MMBT5551LT1G'


def main():
    coil=json.loads(CONTROL_SPEC.read_text())['coil']
    prior=json.loads((SIM/'reverb-flyback.json').read_text())
    optical=json.loads((SIM/'return-contact-drive.json').read_text())['dc']
    rows=[]
    for t,frac,v in product((-25,23,70),(-.10,.10),coil['voltage_V']):
        r=960*(1+frac)*(1+.00393*(t-23))
        i_max=v/r
        # VBE saturation up to 1.0 V in the data sheet's 10/50 mA tests.
        # Extend it to 1.1 V, and VCE to 0.4 V including temperature effects.
        ib_min=(3.8-1.10)/(1000*1.02)-1.10/(4700*.98)
        min_coil_v=(v-.4)*r/(r+coil['wire_resistance_screen_ohm'])
        hot_pickup=9*(1+.00393*(t-23))
        rows.append(dict(coil_temperature_C=t,coil_R_ohm=r,supply_V=v,maximum_collector_A=i_max,
            min_base_A=ib_min,forced_current_gain=i_max/ib_min,
            available_coil_V=min_coil_v,temperature_scaled_pickup_V=hot_pickup,
            pickup_room_V=min_coil_v-hot_pickup,forced_transistor_W=.4*i_max+1.10*5.25/980))
    assert all(r['forced_current_gain']<10 and r['pickup_room_V']>0 for r in rows)
    # Worst added current uses a shorted base-emitter junction, then adds gate supply current.
    extra=5.25/980+.0001
    hold=176e-6*(4.6-3.3)/(.030+optical['held_logic_additional_A']+extra)
    assert hold>.005
    leakage=20e-6;Rb=4700*1.02;base_tail_floor=Rb*leakage
    reverse_available=.55/Rb-leakage
    capacitive_tail=4e-9*Rb*log((.55-base_tail_floor)/(.30-base_tail_floor))
    delays=[]
    for charge_nC in (1,5,10,50,100):
        storage=charge_nC*1e-9/reverse_available
        delays.append(dict(assumed_stored_nC=charge_nC,base_discharge_s=storage+capacitive_tail,
                           trip_to_settled_s=prior['worst']['trip_to_settled_trial_s']+storage+capacitive_tail))
    available=.025-prior['worst']['trip_to_settled_trial_s']-capacitive_tail
    max_charge=reverse_available*available
    assert 50e-9<max_charge<100e-9
    peak=max(r['maximum_collector_A'] for r in rows)
    one_leg_without_tvs=2*820*1.02*peak+1.1+max(coil['voltage_V'])+1.
    report=dict(checkpoint='CB-331',hardware_verified=False,candidate=PART,pinout={'1':'base','2':'emitter','3':'collector'},
        power_MOS_replaced='Q2 AO3400A; all three optical-input sinks remain AO3400A',
        command='REV_Q AND held run permission, SN74LVC1G08; retain 1k R341 and use 4.7k base to emitter',
        rows=rows,extra_held_A=extra,held_logic_s=hold,peak_collector_voltage_trial_V=prior['hot_TVS_plus_wiring_trial_V'],
        one_resistor_leg_and_TVS_open_peak_V=one_leg_without_tvs,collector_rating_V=160.,
        Rbleed_effective_ohm=Rb,worst_net_base_discharge_A=reverse_available,tail_floor_V=base_tail_floor,
        base_tail_s=capacitive_tail,stored_charge_sensitivity=delays,maximum_stored_charge_for_25ms_C=max_charge,
        sources=['https://www.onsemi.com/download/data-sheet/pdf/mmbt5550lt1-d.pdf',
                 'https://www.ti.com/lit/ds/symlink/sn74lvc1g08.pdf'],
        limits='Q2 base storage has no guaranteed switching maximum in this data sheet. The 4 nF tail and constant extraction model are sensitivities. Minimum base drive assumes a valid 5 V logic rail. Pickup scaling is an ampere-turn approximation. Verify storage, terminal waveforms and hot coil pickup before layout.')
    (SIM/'reverb-driver-margin.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
