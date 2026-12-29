"""Determine whether winding resistance and charge pulses consume the heater margin."""
import json
from concurrent.futures import ProcessPoolExecutor

from check_heater_parts import AMP, evaluate


def pulses(job):
    nominal, line, overload, temp, esr, copper, dcr, cap, series = job
    corner = dict(copper_C=copper,dcr_factor=dcr,cap_factor=cap,series_ohm=series)
    result = evaluate((nominal,line,overload,33000,temp,esr),winding_corner=corner)
    return dict(corner=corner,series_loss_W=result['winding_rms_A']**2*series,**result)


if __name__ == '__main__':
    # Each tolerance combination is checked against the unmodified feed.
    # One upstream resistor dissipates the measured full-winding I²R.
    profiles = [(20,.8,1.2,.003,'125C'),(80,1.2,.8,.045,'cold'),
                (20,.8,1.2,.012,'25C'),(80,.8,1.2,.003,'125C')]
    cases = [(n,line,over,temp,esr,cu,dcr,cap,series)
             for n,line,over in [(220,.9,False),(220,.9,True),(120,.9,True),(120,1.1,False)]
             for cu,dcr,cap,esr,temp in profiles for series in (0,.033,.068)]
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(pulses,cases))
    dest = AMP/'simulation/heater-charge-pulses.json'
    dest.write_text(json.dumps(dict(checkpoint='CB-241',rows=rows,hardware_verified=False),indent=1)+'\n')
