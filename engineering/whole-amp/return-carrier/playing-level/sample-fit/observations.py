"""Fit provisional two-port values using the same alternating probes as the bench."""
from pathlib import Path
import csv, math, hashlib
import numpy as np

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[3]/'scope-link/evidence/2026-12-27-mable'
SWEEP = BENCH/'input-sweep/paired-levels.csv'
RAMP = BENCH/'matched-input/matched.csv'
REF = (15.8113883008419, 1., 7.799288355, .1)
LO = (14.624, *REF[1:])
HOLD = (20, 40, 80, 200, 500, 1000, 2500, 5000, 10000, 20000)
KEYS = ('ratio', 'port_nF', 'leak_uH', 'core_H')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def records(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def response(p, freq, ext=2.7):
    n, port, leak, core, *loss = p
    s = 2j * np.pi * np.asarray(freq)
    probe = 1e-7 + s * 20e-12
    load = 1/49700. + s*(port+ext)*1e-9
    z = .6 + s*leak*1e-6
    def voltage(y, yp):
        a = 1 + 164.2*y
        m = 1/(s*core) + n*n*y/a
        for r, l in zip(loss[::2],loss[1::2]):
            m += 1/(r+s*l)
        b = 1 + z*m
        d = b + 50*(m+yp*b)
        return abs(b/d), abs(n/a/d)
    low = voltage(load, probe)[0]
    high = voltage(load+probe/2, 0)[1]
    return np.column_stack((low,high))*.2


def residual(p, rows, ext=2.7):
    freq, iv, ov = rows.T
    return 20*np.log10(response(p, freq, ext)/rows[:,1:])


def fit(rows, ext=2.7, order=1):
    # Minimize log-voltage errors in both independent sweeps.
    # Use log parameters for positive values and a damped step.
    x = np.log([*LO, *[95.,.06, 150.,.7][:2*order]])
    def error(v):
        return residual(np.exp(v), rows, ext).ravel()
    for _ in range(80):
        a = error(x)
        mat = np.array([(error(x+h)-error(x-h))/2e-5 for h in np.eye(len(x))*1e-5]).T
        step = np.linalg.lstsq(mat, -a, rcond=None)[0]
        for scale in (1,.5,.25,.125,.0625,.03125,.015625):
            y = x + scale*np.clip(step,-1.,1.)
            if np.linalg.norm(error(y)) < np.linalg.norm(a):
                x = y
                break
        else:
            break
        if np.linalg.norm(step) < 1e-8:
            break
    assert np.linalg.matrix_rank(mat) == len(x)
    return np.exp(x).tolist()


def readings():
    rows = np.array([[float(row[key]) for key in ('hz','input_Vpp','output_Vpp')]
                     for row in records(SWEEP)])
    assert len(rows) == 33
    return rows


def select(rows):
    return ~np.isin(rows[:,0], HOLD)
