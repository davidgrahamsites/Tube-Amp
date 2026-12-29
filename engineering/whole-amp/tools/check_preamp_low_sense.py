"""Check two independently wired discharge detectors at their installed limits."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path


SIM = Path(__file__).resolve().parents[1] / 'simulation'
HIGH = (68000 * .95, 68000 * 1.05)
LOW = (12000 * .98, 12000 * 1.02)
TAP_LEAKAGE = 2.25e-6
ACTIVE_SOURCE = .25e-6


def crossings(pin_bounds):
    # KCL at the tap. Positive leakage flows out of the tap.
    values = [pin * (1 + 3*top/(bottom/2)) + leakage * 3*top
              for pin, top, bottom, leakage in product(pin_bounds, HIGH, LOW, (-TAP_LEAKAGE, TAP_LEAKAGE))]
    return [min(values), max(values)]


def stress(raw):
    rows = []
    for count in (2, 3):
        trials = []
        for tops in product(HIGH, repeat=count):
            for lower in (0., LOW[0]/2, LOW[1], LOW[1]/2):
                current = raw / (sum(tops) + lower)
                trials.append((max(tops)*current**2, max(tops)*current, lower*current))
        rows.append(dict(live_upper_resistors=count, max_resistor_W=max(x[0] for x in trials),
                         max_resistor_V=max(x[1] for x in trials), max_unclamped_tap_V=max(x[2] for x in trials)))
    return rows


def fault_replay(rising_limit):
    rows = []
    for voltage, side, fault in product((0., 20., 24., 29., 267., 550.), ('A','B'),
            ('half_reading','upper_open','one_upper_short','lower_short','one_lower_open',
             'clamp_short','output_stuck_proven','output_disconnected','socket_absent')):
        # A conservative upper switching level suffices to expose a false permission.
        good = voltage < rising_limit
        if fault=='half_reading':
            bad = voltage/2 < rising_limit
        elif fault in ('upper_open','lower_short','clamp_short','output_stuck_proven'):
            bad = True
        elif fault in ('socket_absent','output_disconnected'):
            bad = False
        elif fault=='one_upper_short':
            bad = voltage * 210/142 < rising_limit
        else:
            bad = voltage * (12/216)/(6/210) < rising_limit
        a, b = (bad,good) if side=='A' else (good,bad)
        rows.append(dict(rail_V=voltage, faulty_side=side, fault=fault, proof_A=a, proof_B=b,
                         allows_counting=a and b))
    assert all(not row['allows_counting'] for row in rows if row['rail_V'] >= 20)
    return rows


def main():
    prior = SIM/'preamp-restart.json'
    charge = json.loads(prior.read_text())
    raw = charge['initial_early_ceiling_V']
    # Industrial LT6703HV-3 full-temperature, 5 V figures, plus 5 mV
    # each way for supply, load and installed ground error. Verify mounted.
    rising = crossings((.392-.005, .408+.005))
    falling = crossings((.3835-.005, .4035+.005))
    max_ratio = 1 + 3*HIGH[1]/(LOW[0]/2)
    c_min = min(r['pre_cap_F'] for r in charge['rows'])
    r_min = min(r['R17_ohm'] for r in charge['rows'])
    off_source = charge['leakage_A'] + 2*ACTIVE_SOURCE
    slew = (raw/r_min + off_source)/c_min
    latency = .0002  # end-to-end acceptance limit, including sensor, wire, vote and asynchronous clear
    blind_ceiling = rising[1] + .010*max_ratio + slew*latency + charge['injected_step_V']
    max_bleed = (3*HIGH[1] + LOW[1]/2)/2
    equilibrium = off_source * max_bleed
    dwell = charge['dwell_trials'][-1]
    ceiling = max(equilibrium, charge['low_qualification_V'], dwell['early_bound_V']) + charge['injected_step_V']
    bounds = [3*HIGH[0]/2,111000.]
    # Each active input can source 0.25 uA. At and above 10 V, 111k
    # bounds the weakest intact load even after subtracting both currents.
    assert 10/max_bleed-2*ACTIVE_SOURCE >= 10/bounds[1]
    # Maximum 5 mA, 25 C zener limit and 0.11 percent per K up to 150 C.
    clamp_hot = 19.1*(1+.0011*(150-25))
    clamp_feed = raw/(3*HIGH[0])
    stresses = stress(raw)
    assert stresses[0]['max_resistor_W'] < 2 and stresses[0]['max_resistor_V'] < 350
    assert clamp_feed < .005 and clamp_hot < 36
    assert equilibrium < falling[0] and blind_ceiling < charge['low_qualification_V']
    assert ceiling < charge['minimum_reset_V']
    result = dict(checkpoint='CB-352',hardware_verified=False, comparator='LT6703HVIS5-3#TRPBF',
                  top_part='CPF268K000FKE14', lower_part='MBB02070C1202FRP00', clamp_part='BZX55C18',
                  top_each_bounds_ohm=HIGH, lower_each_bounds_ohm=LOW, nominal_combined_ohm=105000.,
                  intact_resistive_bounds_ohm=[(3*HIGH[0]+LOW[0]/2)/2,max_bleed],
                  audio_load_bounds_ohm=bounds, leakage_abs_per_tap_A=TAP_LEAKAGE,
                  outward_active_current_per_tap_A=ACTIVE_SOURCE, rising_rail_V=rising, falling_rail_V=falling,
                  end_to_end_clear_limit_s=latency, maximum_slew_V_per_s=slew,
                  allocated_overdrive_V=.010, rail_overdrive_V=.010*max_ratio,
                  bounded_charge_step_V=charge['injected_step_V'], dynamic_rail_ceiling_V=blind_ceiling,
                  worst_single_bleed_equilibrium_V=equilibrium, four_second_rebound_ceiling_V=ceiling,
                  reset_margin_V=charge['minimum_reset_V']-ceiling, stress_at_550_V=stresses,
                  clamp_open_lower_max_feed_A=clamp_feed, clamp_hot_upper_V=clamp_hot,
                  clamp_max_W=clamp_hot*clamp_feed, faults=fault_replay(rising[1]),
                  input_sha256={prior.name:sha256(prior.read_bytes()).hexdigest()},
                  sources=['https://www.analog.com/media/en/technical-documentation/data-sheets/670323fd.pdf',
                           'https://www.vishay.com/docs/31021/cpf.pdf','https://www.vishay.com/docs/28766/mbxsma.pdf',
                           'https://www.vishay.com/docs/85604/bzx55.pdf'],
                  scope='Two physically independent rail pickups, references and returns. Both active-low proofs and valid control power are necessary to count before a new start. The static fault sweep assumes one fault at a time. Mounted input leakage, thresholds, ground offsets, carrier supplies, reset response, high-voltage spacing and cooling require prototype evidence.')
    (SIM/'preamp-low-sense.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
