"""Check extra stored charge and the additional held input branch."""
from math import exp
from auxiliary import g

def calculate():
    c=45e-6
    time=150e-6
    rail=550-(550-297.4)*exp(-time/(646*c))
    charges=dict(first_feedthrough=1e-9*550,local=g.CUT['local_charge_trial_C'],
                 first_gate=79.2e-9*11+20e-9,first_source=(11/14250+10e-6)*time,
                 receivers=2*6.8e-9*11,first_leak=.0001*time)
    assert abs(rail+(charges['first_feedthrough']+charges['local'])/c-g.CUT['bounded_pre_peak_V'])<1e-8
    def bound(cf):
        q=dict(charges,second_feedthrough=cf*550,gate_drain=36e-12*550,
               second_gate=10e-9*11+20e-9,second_leak=50e-6*time)
        ordinary=rail+sum(q.values())/c
        extra=(11/47+11/142.5)*time
        fault=ordinary+extra/c
        return dict(charges_C=q,peak_V=ordinary,two_live_sources_C=extra,
                    extreme_V=fault,spare_C=(300-fault)*c,extra_F=(300-fault)*c/550)
    # Limit the shared 5 V calculation to the example operating point in TI table 9-4.
    pull=2*121/7790
    pin=.1398
    i=pin/.70/18.508106
    single=4*1.82e6*.99
    short=1/(1/single+1/(3*1.82e6*.99))
    result=dict(hardware_verified=False,through_V=rail,nominal=bound(120e-12),extra=bound(1e-9),
        pull_A=pull/11,pull_W=pull,driver_input_example_W=pin,driver_output_example_W=.0507,
        spare_example_W=.0507-pull,required_input_example_A=i,branch_input_A=.015,
        spare_input_example_W=(.015-i)*18.508106,
        short_return_ohm=short,max_reverse_at300_A=300/short,short_return_at550_W=550**2/short,
        one_return_resistor_at550_V=550*1.01/(1.01+2*.99),
        one_return_resistor_at550_W=(550*1.01/(1.01+2*.99))**2/(1.82e6*1.01),
        unpowered_division_V=550*36/(8000+36),unpowered_leak_offset_V=10e-6*8610)
    assert result['max_reverse_at300_A']<1e-4 and result['extra']['spare_C']>0
    return result

if __name__=='__main__':print(calculate())
