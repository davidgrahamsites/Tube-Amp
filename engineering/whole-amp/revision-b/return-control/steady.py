"""Separate exclusive states from independent current maxima. No change to frozen feed rows."""
from itertools import product

def lit(vp,fanout=4,leak=5e-6):
    # A reset pin sees up to four gate inputs at 1 uA and the 300 nA off drain.
    # All three released signals source no timer MR pins directly.
    mr=3*((3.4-.4)/70000)
    reset=3*(3.4/99000-(fanout+.3)*1e-6)
    # R9 includes the 1 M + 10k read divider. Include a 10 M instrument and .1 uA extra.
    normal=vp/(.99*1110000)+vp/1e7+leak+.1e-6
    fault=vp/99000-normal
    # In stable silence MUTE is high. With PLAY it is low and the buffer is near ground.
    # All high pins have at least 2 V. Retain the original clamp budgets on all pins.
    pins=3*2/100980
    return dict(MR_mA=1000*mr,RESET_mA=1000*reset,FAULT_mA=1000*fault,
                pins_mA=1000*pins,reduction_mA=1000*(mr+reset+fault+pins))

def states(cases,led):
    out=[]
    for p in cases:
        terms=lit(p['VP_V'])
        addition=p['addition_mA']
        low=addition-terms['reduction_mA']
        dark=addition-led*1000+.100
        out.append(dict(J2_V=p['J2_V'],D1_V=p['D1_V'],right_on=p['right_on'],limits=terms,
              stable_lit_mA=low,stable_dark_mA=dark,extra_to_35_uA=1000*(35-max(low,dark)),
              adverse_50uA_fault_mA=addition-lit(p['VP_V'],leak=50e-6)['reduction_mA']))
    return out

def resistor_fault_mW():
    # IN-to-OUT short with independent 267 ohm and 1.1 k branch spreads.
    return max((15.75/(1+544.5*(1/a+1/b)))**2*1000/a
               for a,b in product((267*.995,267*1.005),repeat=2))
