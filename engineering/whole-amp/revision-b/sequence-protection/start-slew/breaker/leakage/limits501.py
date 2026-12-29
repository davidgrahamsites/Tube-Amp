"""Compare leakage, choke loss, and the explicit upper charge model."""
import math
import feed
import budget

def charge(t,rg=313.5):
    # Keep FB-496 1 nF stress. Add the reserve transistor and three trial diodes.
    # Retain the old 150 us charge terms even in shorter exposure tests.
    old=budget.calculate()['extra']
    q0=sum(old['charges_C'].values())
    fixed=dict(reserve_feed=1e-9*550,reserve_gate=10e-9*11+20e-9,
               reserve_coupling=36e-12*550,reverse_and_catch=3*80e-12*550,
               reserve_leak=50e-6*150e-6)
    c=45e-6
    # One-way charge transfer through all enabled drive resistances is an adverse case.
    q=t*1e-6*(11/47+2*11/rg)
    peak=550-(550-297.4)*math.exp(-t*1e-6/(646*c))+(q0+sum(fixed.values()))/c
    return dict(time_us=t,prior_fixed_C=q0,extra_C=fixed,additional_source_C=q,
              rail_V=peak,live_fault_V=peak+q/c,remaining_C=(300-peak)*c-q)

def calculate():
    def dc(r):return 100*646.01/(r+646.01)
    lo,hi=0.,200.
    for _ in range(50):
        mid=(lo+hi)/2
        if charge(mid)['live_fault_V']<300:lo=mid
        else:hi=mid
    short=(3*4/7)*220000*.99
    return dict(prior_DC_margin_uA=dc(7352800),new_zero_drop_margin_uA=dc(888800),
        grounded_short_ohm=short,total_shunt_at550_W=550**2/short,single_V=550*1.01/2.99,
        single_W=(550*1.01/2.99)**2/(220000*1.01),
        old_gates=charge(150,142.5),charge=[charge(x)for x in (100,120,130,150)],all_sources_ceiling_us=lo,
        reference_loss_W=.15**2*75,trial_loss_W=.15**2*60,reference_drop_V=.15*75,trial_drop_V=.15*60,
        proposed_A=[1/25.2,1.06/22.8],prior_A=[2/25.2,2.18/22.8])
if __name__=='__main__':
    a=calculate()
    print({k:v for k,v in a.items() if k!='charge'})
    print([(x['time_us'],x['rail_V'],x['live_fault_V']) for x in a['charge']])
