"""CB-038. Check a fail-dark isolated READY channel, including the LED shunt."""
from itertools import product
import json
from pathlib import Path

MODULE=Path(__file__).resolve().parents[1]


def levels(r_ohm):
    # At 2 mA the manufacturer bounds Vf. Test current that the source can deliver
    # at that voltage to establish whether the guaranteed 2 mA point is reached.
    # For 560 ohms, the high-Vf bound at 2 mA also bounds Vf below 2 mA.
    total_low=(2.9-1.7-.250)/(r_ohm*1.01)
    total_high=(3.5-.95)/(r_ohm*.99)
    return dict(ballast_ohm=r_ohm,available_mA_at_1p7V=1000*(total_low-1.7/(47000*.99)),
                conditional_max_LED_mA=1000*total_high,
                dark_LED_mV_at_300nA=300e-9*47000*1.01*1000)


def permitted(supply, high_a, high_b, fault, delay_done):
    # high = optocoupler receiver high (dark). Existing rail and safety logic clear PLAY.
    return supply and not (high_a or high_b or fault) and delay_done


if __name__=='__main__':
    states=[]
    for flags in product((False,True),repeat=5):
        states.append(dict(zip(('logic_power_valid','dark_A','dark_B','other_fault','startup_elapsed'),flags),
                           permit_play=permitted(*flags)))
    assert sum(r['permit_play'] for r in states)==1
    design=levels(453)
    assert design['available_mA_at_1p7V']>=2 and design['conditional_max_LED_mA']<6
    assert design['dark_LED_mV_at_300nA']<800
    result=dict(topologies=[levels(560),design],truth_table=states,shunt_ohm=47000,led_overhead_A=.006,
                conditional_raw_A=(.25546+.006)*3.5/(16*.85*.60),
                detector='TPS3700DDCR INB- and OUTB',opto='ACPL-M61L-000E',
                typical_barrier_pF=.6,max_delay_ns_at_datasheet_conditions=80,
                scope='DC resistor and truth-table checks. Detector delays at low overdrive, actual '
                      'voltage ramp, coupled capacitance, powered-off receiver and wiring require verification.')
    (MODULE/'results/optical-ready.json').write_text(json.dumps(result,indent=1)+'\n')
