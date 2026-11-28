"""CB-031. Integrate the modeled mute-bridge load while its reserve charges."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from bridge_dc_load import point
from charge_ready import window
from vendor_bridge import DIODE_SHA
import fixed_gain as gain


def integrate(voltage, current, target, capacitance):
    # Integral of C dV / net current, with an explicit point at the endpoint.
    axis = np.append(voltage[voltage < target], target)
    net = np.interp(axis, voltage, current)
    if min(net) <= 0:
        return None
    return float(capacitance*np.trapezoid(1/net, axis))


def main(model_path):
    source = Path(model_path).read_bytes()
    assert sha256(source).hexdigest() == DIODE_SHA
    card = '.MODEL DI_US1G' + source.decode().split('.MODEL DI_US1G',1)[1]
    trip = window(40400)
    low_limit = 25.230/(120*1.001)**1.016
    high_limit = 22.980/(120*.999)**.94
    voltage = np.linspace(0,2.1,421)
    rows = []
    for temperature in (-25,25,85,125):
        bridge = np.array([point(card,temperature,v,3.3,.08)['DC_A'] for v in voltage])
        # Allow 1 mA from the local stored supply; all other electronics use the isolated feed.
        load = bridge + .001
        for uf,limit in product((.8*(3300+10),1.2*(3300+10)),(low_limit,high_limit)):
            net = limit-load
            idx = np.searchsorted(voltage,1.94)
            droop_axis = np.r_[1.94,voltage[idx:][voltage[idx:]>1.94]]
            droop_load = np.interp(droop_axis,voltage,load)
            to_floor = integrate(droop_axis,droop_load,2.075,uf*1e-6)
            rows.append(dict(temperature_C=temperature,current_limit_A=limit,capacitance_uF=uf,
                bridge_current_at_2p075V_A=np.interp(2.075,voltage,bridge),
                full_mute_ready_s=integrate(voltage,net,trip['rising'][1],uf*1e-6),
                to_2p075V_s=integrate(voltage,net,2.075,uf*1e-6),
                full_mute_droop_2p075_to_1p94_s=to_floor,
                from_lowest_falling_trip_to_1p94_s=integrate(
                    droop_axis,droop_load,trip['falling'][0],uf*1e-6)))
    data=dict(diode_sha256=DIODE_SHA,ready_rising_high_V=trip['rising'][1],ready_falling_low_V=trip['falling'][0],bank_extra_load_mA=1,
        assumptions='Ideal bounded current fed to the capacitor, matched bridge, no regulator startup or dropout, '
                    'no reverse current, steady full MUTE, numerical grid 5 mV. Unreachable targets are null.',
        rows=rows)
    (gain.MODULE/'results/bank-startup.json').write_text(json.dumps(data,indent=1)+'\n')


if __name__=='__main__':
    main(sys.argv[1])
