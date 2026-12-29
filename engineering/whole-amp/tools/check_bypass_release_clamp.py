"""Compare faster suppressors at held coil voltage against reset and drain limits."""
from itertools import product
import json

from check_bypass_coil_release import ROOT, PICKUP, simulate

# ST SMBJ data, 25 C. Each tuple gives the hot-voltage formula's published
# Vcl, Ipp and dynamic resistance for 10/1000 and 8/20 microsecond pulses.
PARTS = {
    'SMBJ24A-TR': (26.7, .00096, (38.9,16,.587), (50,80,.256)),
    'SMBJ28A-TR': (31.1, .00098, (45.4,13.8,.802), (59,68,.363)),
    'SMBJ36A-TR': (40.0, .00100, (58.1,10.3,1.35), (76,52,.611)),
}


if __name__ == '__main__':
    pickup = json.loads(PICKUP.read_text())
    selected = next(s for s in pickup['settings'] if s['setting_V']==pickup['candidate_setting_V'])
    supply = selected['high_V']
    ac_loss = json.loads((ROOT/'control-switching/results/ac-loss/screen.json').read_text())
    cutoffs = [max(r['detection_delay_s']) for r in ac_loss['cases'] if 'detection_delay_s' in r]
    assert len(cutoffs)==72
    sense = max(cutoffs)
    cold_r = 150*.9*(1-.00393*25)
    rows = []
    for (part, (vbr, alpha, long, short)), inductance in product(PARTS.items(), (.5, 1, 2)):
        # Coldest TVS with a still-powered coil gives the slowest current decay.
        cold_knee = vbr*(1+alpha*(-25-25))
        # Use a flat lower clamp envelope above the 1 mA breakdown test current.
        run = simulate(supply,cold_r,inductance,'tvs_only','unpowered',cold_knee,4e-6,.001)
        current = run['current_at_loss_A']
        hot_bound = max(v-r*(i-current) for v,i,r in (long,short))*(1+alpha*(150-25))
        total = sense + run['to_1mA_s'] + .005
        rows.append(dict(part=part, inductance_H=inductance, electrical_s=run['to_1mA_s'],
                         cold_clamp_V=cold_knee, conditional_total_s=total,
                         hot_drain_plus_overshoot_V=hot_bound+2, run=run))
    chosen = next(r for r in rows if r['inductance_H']==2 and
                  r['conditional_total_s']<.020 and r['hot_drain_plus_overshoot_V']<60)
    fine = simulate(supply,cold_r,2,'tvs_only','unpowered',chosen['cold_clamp_V'],1e-6,.001)
    assert abs(fine['to_1mA_s']-chosen['electrical_s'])<10e-6
    d = dict(checkpoint='CB-281', primary_interruption_verified=False,
             comparative_target_s=.020, detector_cases=len(cutoffs), ac_detect_s=sense,
             contact_allocation_s=.005, harness_overshoot_V=2, mosfet='CSD18543Q3A',
             required_active_gate_V=4.5, max_datasheet_Ron_at_4p5V_ohm=.0156,
             candidate=chosen['part'], rows=rows, refinement=fine, hardware_verified=False)
    (ROOT/'simulation/bypass-release-clamp.json').write_text(json.dumps(d,indent=1)+'\n')
