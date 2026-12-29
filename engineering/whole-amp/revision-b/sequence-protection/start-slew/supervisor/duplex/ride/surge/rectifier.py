"""Sensitivity model of a rectifier with unknown input impedance and energy storage."""
from itertools import product
import numpy as np

LABELS = ("line_V","phase_deg","uF","source_ohm","added_ohm","precharge_fraction","input_W")
TRIALS = [0, 10, 2*5.6*.90, 3*5.6*.90, 3*5.6*1.10, 4*5.6*.90, 4*5.6, 4*5.6*1.10]


def solve(rows, step_us):
    volts, angle, c_uF, parasitic, ohm, fraction, watts = np.array(rows).T
    peak = volts*np.sqrt(2)
    hz = np.where(volts<160,60,50)
    phase = np.deg2rad(angle)
    step = step_us*1e-6
    dt = step/(c_uF*1e-6)
    v = fraction*peak
    resistance = parasitic + ohm
    factor = -np.expm1(-dt/resistance)
    mx = total = steady = vac2 = start = np.zeros_like(v)
    minimum = np.full_like(v,1e6)
    n = round(.1/step)
    # Exact RC update for a held source and load current within each step.
    # Snap a transition from blocked to conducting to the next sample.
    for j in range(n):
        t = (j+.5)*step
        line = np.abs(peak*np.sin(2*np.pi*hz*t+phase))
        load = watts/np.maximum(70,v) if t>=.010 else np.zeros_like(v)
        delta = line-v
        i = np.maximum(0,delta/resistance)
        mx = np.maximum(mx,i)
        v = np.where(delta>=0,v+(delta-resistance*load)*factor,
                     np.maximum(line,v-dt*load))
        total = total+step*i*i
        if t<.010:
            start = start+step*i*i
        if t>=.050:
            steady = steady+step*i*i
            minimum = np.minimum(minimum,v)
            vac2 = vac2+step*(line-ohm*i)**2
    rms = np.sqrt(steady/.05)
    return dict(peak_A=mx, first_10ms_A2s=start, all_A2s=total, rms_A=rms,
                dissipation_W=ohm*rms**2, min_bulk_V=minimum, terminal_Vrms=np.sqrt(vac2/.05),
                resistor_J=ohm*total)


def matrix():
    # Synthesize settings and retained charge independently. Match three full cycles
    # at 60 Hz or five half cycles at 50 Hz in the last 50 ms.
    a = np.array(list(product((108,120,132,198,220,242), range(0,180,15), (100,150,220),
                              (.5,5.2), TRIALS, (0,.5,.9), (34.,41.))))
    rough = solve(a, 20)
    indices = set()
    masks = []
    for lo in [True, False]:
        for branch, values in (("bare",[0]), ("ten",[10]), ("two",[TRIALS[2]]),
                               ("single_short",TRIALS[3:5]), ("proposed",TRIALS[5:])):
            idx=np.flatnonzero(((a[:,0]<160)==lo)&np.isin(a[:,4],values))
            masks.append((120 if lo else 220,branch,idx))
            for field, data in rough.items():
                pick = np.argmin if field in ("min_bulk_V","terminal_Vrms") else np.argmax
                for power in (34,41):
                    z = idx[a[idx,6]==power]
                    indices.add(int(z[pick(data[z])]))
    fine = np.array(sorted(indices))
    half = solve(a[fine],5)
    final = solve(a[fine],2.5)
    err = {key:max(abs(v-final[key])/np.maximum(1e-8,final[key])) for key,v in half.items()}
    err_with = {key:max((abs(v-final[key])/np.maximum(1e-8,final[key]))[a[fine,4]>0]) for key,v in half.items()}
    answer = {}
    for selector, branch, idx in masks:
        mask = np.isin(fine,idx)
        stats = {}
        for field in rough:
            pick = min if field in ("min_bulk_V","terminal_Vrms") else max
            stats[field]=float(pick(pick(rough[field][idx]),pick(half[field][mask]),pick(final[field][mask])))
        stats["at_34W_loss_W"]=float(max(rough["dissipation_W"][idx[a[idx,6]==34]]))
        answer.setdefault(selector,{})[branch] = stats
    ref = solve([[230,90,200,5.2,0,0,0]],2.5)
    return dict(fields=list(LABELS), rows=len(a), refined_cases=len(fine), steps_us=[20,5,2.5],
                half_step_relative=err, with_resistors_relative=err_with,
                example_at_230V={k:float(ref[k][0]) for k in ("peak_A","first_10ms_A2s")},
                settings=answer)

