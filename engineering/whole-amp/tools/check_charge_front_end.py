"""Bound the independent analog current-veto thresholds and replay CB-274 at both extremes."""
import json
from itertools import product
from pathlib import Path

SIM=Path(__file__).resolve().parents[1]/'simulation'
# Resistance budget includes 0.1% initial tolerance and 25 ppm/K over 100 K.
TOL=.0035
VREF=2.5
VREF_TOL=.0055
SHUNT_TOL=.015
STAGES={'live':27400.,'first':9530.,'final':2430.}


def bounds(top, shunt_tol=SHUNT_TOL):
    extrema=[]
    for directions in product((-1,1),repeat=7):
        ref_dir,gain_dir,offset_dir,trip_dir,shunt_dir,amp_dir,cmp_dir=directions
        ref=VREF*(1+ref_dir*VREF_TOL)
        gain=50*(1+gain_dir*TOL)/(1-gain_dir*TOL)
        pedestal=ref/(1+249*(1-offset_dir*TOL)/(1+offset_dir*TOL))
        trip=ref/(1+top/10000*(1-trip_dir*TOL)/(1+trip_dir*TOL))
        # OPA197 budget: input offset, temperature drift, low-rail CMRR and bias.
        # Extra allowance covers the 5 V supply and nonideal closed-loop gain.
        vo_error=amp_dir*((1+gain)*.00055+.001)
        # Comparator budget covers offset, common-mode error, bias and hysteresis.
        cmp_error=cmp_dir*.012
        shunt=.1*(1+shunt_dir*shunt_tol)
        extrema.append((trip+cmp_error-(1+gain)*pedestal-vo_error)/(gain*shunt))
    return dict(min_A=min(extrema),max_A=max(extrema))


if __name__=='__main__':
    limits={name:bounds(top) for name,top in STAGES.items()}
    checks=[]
    for row in json.loads((SIM/'charge-winding-permit.json').read_text())['rows']:
        ok=[]
        for idx,mark in enumerate(row['commands']):
            trip=limits[('first','final')[idx]]
            least=min(mark['positive_half_A'],mark['negative_half_A'])
            ok.append(dict(live_margin_A=least-limits['live']['max_A'],
                           early_trip_margin_A=trip['min_A']-mark['peak_A'],
                           over_late_A=mark['peak_A']-trip['max_A']))
        checks.append(dict(profile=row['profile'],corners=ok))
    (SIM/'charge-front-end.json').write_text(json.dumps(dict(checkpoint='CB-276',
        parts=['OPA197IDBVR','TLV3202IDR','TLV3201','REF3125AIDBZT'],
        reference_tolerance=VREF_TOL,shunt_tolerance=SHUNT_TOL,resistor_tolerance=TOL,
        upper_divider_ohm=STAGES,thresholds=limits,rows=checks,hardware_verified=False),indent=1)+'\n')
