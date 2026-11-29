"""Replay steady bridge voltage and current to bound diode heat at a 125 °C junction."""
from concurrent.futures import ProcessPoolExecutor
import json
import numpy as np
from reservoir_delivery import RESULTS, rectifier_jobs
from screen_envelope import spice
from trench_bridge_feed import test


def evaluate(job):
    winding = {'RA': 0., 'RB': 0.}
    electrodes = {f'D{i}': 0. for i in range(201,205)}
    row = test((job,25,.00001,.00001), bridge_arms=(winding,electrodes))
    time = np.asarray(spice.vector('time'))
    keep = time >= 5.8
    selected = time[keep]
    dt = np.diff(selected)
    def mean(value):
        return float(np.dot((value[1:]+value[:-1])*.5, dt)/(selected[-1]-selected[0]))
    def node(name):
        return np.asarray(spice.vector(f'v({name})'))[keep]
    results = {}
    for idx,(anode,cathode) in enumerate((('ac1','bridge_p'),('ac2','bridge_p'),
                                          ('bridge_n','ac1'),('bridge_n','ac2')),201):
        ref = f'D{idx}'
        volts = node(anode)-node(cathode)
        current = np.asarray(spice.vector(f'@d{idx}[id]'))[keep]
        forward = mean(np.maximum(volts,0)*np.maximum(current,0))
        reverse = np.maximum(-volts,0)
        assert reverse.max()<100 and abs(reverse.max()-row['diodes'][ref]['reverse_steady_V'])<1e-5
        # Apply the 100 V, 125 °C maximum during every reverse-biased interval.
        # This bounds cycle-average leakage loss if reverse current increases
        # monotonically with bias and junction temperature over the sampled range.
        reverse_upper = .0135*mean(reverse)
        results[ref]=dict(mean_forward_W=forward, mean_reverse_voltage_V=mean(reverse),
                          reverse_peak_V=float(reverse.max()), leakage_heat_upper_W=reverse_upper,
                          total_at_125C_upper_W=forward+reverse_upper)
    return dict(deck=row['deck_sha256'], mains_V=row['mains_V'], load=row['load'], curve=row['curve'], diodes=results)


def mutual_limits(rows):
    limits = {}
    for self_path in (70,80,90,100):
        allowed = []
        for row in rows:
            loads = [v['total_at_125C_upper_W'] for v in row['diodes'].values()]
            for power in loads:
                allowed.append((125-70-self_path*power)/(sum(loads)-power))
        limits[str(self_path)] = min(allowed)
    return limits


def main():
    with ProcessPoolExecutor(max_workers=3) as workers:
        rows = list(workers.map(evaluate,rectifier_jobs()))
    maxima = {ref:max(row['diodes'][ref]['total_at_125C_upper_W'] for row in rows) for ref in rows[0]['diodes']}
    report = dict(checkpoint='CB-144',source='https://www.st.com/resource/en/datasheet/stpst10h100sb.pdf',
                  scope='Negligible path resistance, 100 VA winding at 25 °C, 36 fitted forward/line/load cases. Uses 13.5 mA maximum over all reverse biases. Target 125 °C is the upper characterized leakage temperature used here. Heat per diode excludes transient startup, neighbouring dissipation, core temperature and average-current changes due to electrothermal feedback.',
                  diode_max_W=maxima, allowed_mutual_K_W_by_self_K_W=mutual_limits(rows),
                  allowable_self_K_W_at_70C={ref:55/p for ref,p in maxima.items()},
                  max_total_bridge_W=max(sum(v['total_at_125C_upper_W'] for v in r['diodes'].values()) for r in rows),
                  rows=rows)
    (RESULTS/'trench-rectifier-heat.json').write_text(json.dumps(report,indent=2)+'\n')
    print(maxima, report['allowable_self_K_W_at_70C'], report['max_total_bridge_W'])


if __name__=='__main__':
    main()
