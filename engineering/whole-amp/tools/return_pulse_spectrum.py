"""Integrate the final audio-period Fourier coefficient of the CB-415 pulse train."""

import json
import numpy as np

from check_return_pedal_pwm import AUDIO_US, SIM, STOP_US, switching_leg


def leg_fundamental(edges):
    # The leg starts and ends the observation cycle at zero. Integration by
    # parts leaves only the rising and falling edges; constant spans drop out.
    left, right = edges[:-1], edges[1:]
    within = (left[:,0] >= STOP_US-AUDIO_US) & (right[:,0] <= STOP_US)
    slopes = within & (left[:,1] != right[:,1])
    start, end = left[slopes], right[slopes]
    dv = end[:,1] - start[:,1]
    phase = (start[:,0]+end[:,0]) / (2*AUDIO_US)
    width = (end[:,0]-start[:,0]) / AUDIO_US
    return np.sum(dv*np.exp(-2j*np.pi*phase)*np.sinc(width)) / (1j*np.pi)


def pulse_spectrum():
    data = json.loads((SIM/'return-pedal-pwm.json').read_text())
    for capture in data['captures']:
        command = capture['command_samples_V']
        left = leg_fundamental(switching_leg(command,1))
        right = leg_fundamental(switching_leg(command,-1))
        sampled = next(r['switched_bridge_fundamental_Vpk'] for r in data['rows']
                       if r['cap_pF']==capture['cap_pF'] and r['max_step_ns']==5)
        yield dict(cap_pF=capture['cap_pF'], analog_command_Vpk=capture['averaged_bridge_drive_Vpk'],
                   exact_pulse_fundamental_Vpk=float(abs(left-right)),sampled_pulse_fundamental_Vpk=sampled)


if __name__=='__main__':
    print(json.dumps(list(pulse_spectrum()),indent=2))
