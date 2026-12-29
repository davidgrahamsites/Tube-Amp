"""Isolate the CB-482 local capacitor and check three finite switch-conductance ramps."""
from hashlib import sha256
import json
from math import exp, sqrt
from pathlib import Path

import numpy as np

FOLDER = Path(__file__).resolve().parents[1] / 'simulation'


def discharge(initial_v, c_f, on_ohm, ramp_s):
    # Conductance rises linearly to 1/R. With no other current at the port,
    # V/V0 = exp(-integral(G dt)/C), and I=G*V at each instant.
    tau = on_ohm * c_f
    peak_time = min(ramp_s, sqrt(tau * ramp_s))
    peak_a = initial_v * peak_time / (ramp_s * on_ohm) * exp(-peak_time**2 / (2*tau*ramp_s))
    t = np.linspace(0, ramp_s+20*tau, 120001)
    g = np.minimum(t/ramp_s, 1)/on_ohm
    area = np.where(t<=ramp_s, t**2/(2*on_ohm*ramp_s), (t-ramp_s/2)/on_ohm)
    voltage = initial_v * np.exp(-area/c_f)
    energy = float(np.trapezoid(g*voltage**2, t))
    assert abs(max(g*voltage)/peak_a-1)<1e-5
    assert abs(energy/(c_f*initial_v**2/2)-1)<1e-6
    return dict(conductance_rise_s=ramp_s, pulse_peak_A=peak_a, time_of_peak_s=peak_time,
                energy_in_switch_J=energy)


def main():
    file = FOLDER/'preamp-start-stress.json'
    data = json.loads(file.read_text())
    row = next(x for x in data['runs'] if x['name']=='132 V refined')
    initial = row['pass']['cutoff_port']['before_switch']['switch_V']
    result = dict(checkpoint='CB-482', hardware_verified=False,
                  scope='Isolated 1 nF capacitor, initially at the coupled model voltage. Only the switch conductance changes. No external supply or pass-stage input current. The imposed conductance slopes are sensitivities, with no inferred device gate time.',
                  source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),file)},
                  initial_V=initial, capacitance_F=1e-9, on_ohm=12.5,
                  abrupt_initial_A=initial/12.5, stored_J=1e-9*initial**2/2,
                  samples=[discharge(initial,1e-9,12.5,r) for r in (1e-7,1e-6,1e-5)])
    (FOLDER/'preamp-cutoff-ramp.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
