"""Apply the isolated divider and window error budget to the saved CB-270 cycle peaks."""
import json
from pathlib import Path

SIM = Path(__file__).resolve().parents[1]/'simulation'
TOP = 4 * 150_000.
BOTTOM = 1000.
SCALE = (TOP + BOTTOM)/BOTTOM
GAIN_ERROR = .002 + 45e-6 * 165
# Use the full specified temperature span for the box-method drift limits.
# Reserve 0.5 mV input-referred for linearity and 15 nA for the positive pin.
OFFSET = .0003 + 4e-6*165 + .0005 + 15e-9*BOTTOM
RESISTOR_ERROR = .001 + 25e-6*100  # design allowance per part, 25 C to 125 C
WINDOWS = ((20.,120.), (5.,50.))


def indicated_peak(volts, fraction):
    # An open upper path pulls the input to HGND through the intact 1 kohm resistor.
    # Fraction 0.5 represents a gain fault in the sensing chain.
    bounds = []
    for sign in (-1,1):
        upper = TOP*(1-sign*RESISTOR_ERROR)
        lower = BOTTOM*(1+sign*RESISTOR_ERROR)
        if sign < 0:
            lower = 1/(1/lower+1/100e6)
        pin = volts*fraction*lower/(upper+lower)
        indicated = SCALE*(pin*(1+sign*GAIN_ERROR)+sign*OFFSET)
        bounds.append(max(0.,indicated))
    return bounds


def decide(peaks, fraction, lower_check):
    guaranteed = True
    possible = True
    for voltage,(floor,ceiling) in zip(peaks,WINDOWS,strict=True):
        low,high = indicated_peak(voltage,fraction)
        # Bound both the sensor and the ±5% decision thresholds independently.
        guaranteed &= high <= ceiling*.95 and (not lower_check or low >= floor*1.05)
        possible &= low <= ceiling*1.05 and (not lower_check or high >= floor*.95)
    return dict(always_permits=guaranteed,can_permit=possible)


if __name__=='__main__':
    cases = json.loads((SIM/'ht-voltage-permit.json').read_text())['results']
    rows = []
    for case in cases:
        peaks = case['command_peak_V']
        rows.append(dict(profile=case['profile'],line=case['line_scale'],corner=case['paired_corner'],
                         nominal_V=case['unrestricted']['nominal_V'],phase=case['unrestricted']['phase_deg'],
                         peak_V=peaks,indicated_V=[indicated_peak(v,1.) for v in peaks],
                         healthy=decide(peaks,1.,True),open_ceiling_only=decide(peaks,0.,False),
                         open_window=decide(peaks,0.,True),half_gain=decide(peaks,.5,True)))
    result = dict(checkpoint='CB-271',sensor='AMC3330',source='https://www.ti.com/lit/ds/symlink/amc3330.pdf',
                  upper_ohm=TOP,lower_ohm=BOTTOM,rail_V_per_input_V=SCALE,windows_V=WINDOWS,
                  input_offset_allowance_V=OFFSET,gain_allowance=GAIN_ERROR,rows=rows,hardware_verified=False)
    (SIM/'start-detector-window.json').write_text(json.dumps(result,indent=1)+'\n')
