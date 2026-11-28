"""CB-041. Bound the READY LED on a regulated secondary and during its OVP clamp."""
from itertools import product
import json
from pathlib import Path

B=Path(__file__).resolve().parents[1]


def thresholds(reference,current):
    values=[v*(1+rt/rb)+bias*rt for v,rt,rb,bias in product(reference,
            (83500*.999,83500*1.001),(10000*.999,10000*1.001),(-current,current))]
    return [min(values),max(values)]


if __name__=='__main__':
    # Include 5 mV of switch/wiring loss and both 1% resistor endpoints.
    rlow,rhigh=768*.99,768*1.01
    bypass=1.7/(47000*.99)
    worst_min_supply=1.705+rhigh*(.0016+bypass)
    min_for_2mA=1.705+rhigh*(.002+bypass)
    trip=thresholds((.396,.404),25e-9)
    reset=thresholds((.387,.400),25e-9)
    vmax=6.5
    # A passive ballast bounds LED power for ANY forward voltage.
    result=dict(ballast_ohm=768,led_bypass_ohm=47000,gate_pullup_ohm=10000,gate_pulldown_ohm=100000,
        min_feed_for_recommended_on_V=worst_min_supply,min_feed_for_2mA_V=min_for_2mA,
        feed_OV_assert_V=trip,feed_OV_release_V=reset,
        max_normal_current_mA=(trip[1]-.95)/rlow*1000,
        max_fault_current_mA=(vmax-.95)/rlow*1000,
        max_fault_LED_power_mW=vmax**2/(4*rlow)*1000,
        old_453ohm_fault_current_bound_mA=(vmax-.95)/(453*.99)*1000,
        dark_allowed_leakage_uA=.8/(47000*1.01)*1e6)
    # State table applies after power-on delay, outside both hysteresis bands.
    result['settled_logic']=[dict(bank_charged=bank,feed_overvoltage=over,
            OUTA_low=not bank,OUTB_low=over,led_enabled=bank and not over)
            for bank,over in product((False,True),repeat=2)]
    result['power_on_valid_max_us']=450
    result['gate_loss_allowance_V']=.005
    assert worst_min_supply<3.05 and min_for_2mA>3.2
    assert 3.50 < reset[0] < trip[1] < 4
    assert result['max_fault_current_mA']<8 and result['max_fault_LED_power_mW']<14
    (B/'results/ready-overvoltage.json').write_text(json.dumps(result,indent=1)+'\n')
