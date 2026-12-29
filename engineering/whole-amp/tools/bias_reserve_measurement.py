"""Estimate installed grid-reserve capacitance from an observed discharge current."""
import numpy as np

VREF = 1.65
RB = 100_000.
RSH = 2_000.
CAP_SENSE = 9_900_000. + 220_000.
SHUNT_SENSE = 1_100_000. + 220_000.
# These are end-to-end, input-referred measurement requirements for the fixture.
VERR = .050
SHUNT_ERR = .008
TIME_ERR = .00010
PARASITIC_A = 20e-6
MIN_C = 8.
MAX_C = 13.


def capacitance(t, grid, cap, shunt):
    """Inputs are simultaneous, positive magnitudes at the physical terminals."""
    dt = t[-1]-t[0]
    drop = cap[0]-cap[-1]
    if dt <= TIME_ERR or drop <= 2*VERR:
        return None
    # Current entering the negative capacitor from ground reduces |Vcap|.
    # Current from the charging branch may have either sign.
    shunt_i = shunt/RSH + (VREF+shunt)/SHUNT_SENSE
    load = shunt_i + (VREF+cap)/CAP_SENSE
    refill = (grid-cap)/RB
    net = load-refill
    current_err = ((SHUNT_ERR/RSH + .001*np.abs(shunt/RSH))/.999
                   + (2*VERR/RB + .01*np.abs(refill))/.99
                   + .01*(np.abs(load-shunt/RSH)+1e-6)
                   + PARASITIC_A)
    # A further 1 µA allocation bounds integration/interpolation error.
    lo = max(0., np.trapezoid(net-current_err-1e-6,t)/dt)
    hi = np.trapezoid(net+current_err+1e-6,t)/dt
    return dict(drop_V=float(drop), charge_uC=float(np.trapezoid(net,t)*1e6),
                estimated_uF=float(np.trapezoid(net,t)/drop*1e6),
                lower_uF=float(lo*(dt-TIME_ERR)/(drop+2*VERR)*1e6),
                upper_uF=float(hi*(dt+TIME_ERR)/(drop-2*VERR)*1e6))


def decision(pre, off_current, readings, bounds, recovered, frame_ok=True):
    upstream, grid, cap, shunt = readings
    if not frame_ok:
        return "reject data"
    if min(pre) < 35.+VERR or max(pre)>48.-VERR:
        return "reject initial voltage"
    if abs(off_current)>50e-6:
        return "reject load stuck on"
    if min(upstream.min(),grid.min()) < 30.+VERR:
        return "reject bias loss"
    if (shunt.min()-SHUNT_ERR)/RSH < .8e-3 or (shunt.max()+SHUNT_ERR)/RSH > 2.2e-3:
        return "reject pulse current"
    if bounds is None or bounds["lower_uF"] < MIN_C or bounds["upper_uF"] > MAX_C:
        return "reject capacitance"
    if not recovered:
        return "reject recovery"
    return "reserve ready"
