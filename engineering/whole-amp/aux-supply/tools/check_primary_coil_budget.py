"""Budget two independent 24 V contactor coils, mirror sensing and the three reed coils."""
from itertools import product
import json

from check_dedicated_coil_feed import COILS_OHM, COPPER_PER_K, RESULT

# One 24 V supply after the manual switch. Its cold input surge belongs to
# the inlet, since the two automatic contactors only switch transformer T1.
def calculate():
    rail_low,rail_high=24*(1-.01-.02)-.20,24*(1+.01+.02)+.20
    tolerance=.0035
    top=14300+200
    bottom=1000
    # Wider of TI's 12 V and 24 V feedback reference boxes, plus a separate
    # 80 mV allocation each way for ripple and unmeasured line/transient error.
    vlow=.780*(1+top*(1-tolerance)/(bottom*(1+tolerance)))-.080
    vhigh=.823*(1+top*(1+tolerance)/(bottom*(1-tolerance)))+.080
    r_cold=[r*.90*(1-25*COPPER_PER_K) for r in COILS_OHM]
    reed_A=sum(vhigh/r for r in r_cold)
    bleed_W=vhigh**2/(1000*.99)
    divider_W=vhigh**2/((top+bottom)*(1-tolerance))
    output_W=vhigh*reed_A+bleed_W+divider_W
    # 3 W per LP1K0901BD at 24 V and 20 C. +/-10% is a winding allowance.
    kp_r=24**2/3*.9*(1+COPPER_PER_K*(-25-20))
    rows=[]
    for rail,contacts in product((rail_low,rail_high),(0,1,2)):
        # Including both feedback loads even in RUN bounds a stuck feedback wire.
        mirror_A=2*rail/(3300*.99)
        load_A=contacts*rail/kp_r + mirror_A + (output_W/.8+.25)/rail
        rows.append(dict(rail_V=rail,energized=contacts,current_A=load_A,power_W=rail*load_A))
    watts=max(r['power_W'] for r in rows)
    amps=max(r['current_A'] for r in rows)
    return dict(checkpoint='CB-291',hardware_verified=False,
                contactor='Schneider LP1K0901BD',contactors=2,source='Mean Well RS-35-24',
                buck='TI LMZ14201H', top_ohm=top,bottom_ohm=bottom,
                reference_V=[.780,.823],rail_V=[rail_low,rail_high],reed_feed_V=[vlow,vhigh],
                reed_coils_A=reed_A,output_W=output_W,buck_loss_at_80pct_W=output_W*.25,
                preload_W=bleed_W,hot_pickup_margin_V=vlow-.30-9*(1+.004*60),
                cold_contactor_R_ohm=kp_r,min_coil_voltage_V=rail_low-.30,
                minimum_mirror_wetting_A=(rail_low-2)/(3300*1.01),
                mirror_resistor_max_W=rail_high**2/(3300*.99),
                source_budget_W=36*.50*.8, source_budget_A=1.5*.50*.8,
                margin_W=36*.50*.8-watts,margin_A=1.5*.50*.8-amps,rows=rows)


if __name__=='__main__':
    r=calculate()
    assert r['hot_pickup_margin_V']>=.4 and r['margin_A']>0 and r['margin_W']>0
    assert r['min_coil_voltage_V']>=.8*24 and r['rail_V'][1]<=1.15*24
    assert r['minimum_mirror_wetting_A']>.005
    (RESULT.parent/'primary-coil-budget.json').write_text(json.dumps(r,indent=2)+'\n')
