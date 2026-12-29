"""Offline sensitivity check for accepted 100 Hz and 1 kHz traces in block 1."""
import csv
from functools import lru_cache
from math import cos, fsum, hypot, log10, sin, sqrt, tau
from pathlib import Path
from statistics import mean


_SAMPLES = 15_000
_RATE = 250_000  # 12 divisions at 5 ms/div span 60 ms.
_LIMIT = 8.0
_STEPS = {100: (4, 9), 1000: (1, 8)}


def _records(folder):
    """Use fits.csv only as a manifest. Keep retries and other settings out."""
    pending = {(step, hz, read) for hz, steps in _STEPS.items()
               for step in steps for read in range(1, 4)}
    with (folder / 'fits.csv').open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            if int(row['block']) != 1 or int(row['Hz']) not in _STEPS:
                continue
            key = tuple(int(row[k]) for k in ('step', 'Hz', 'read'))
            step, hz, read = key
            name = f'1-{step}-50mV-5ms-{hz}Hz-{read}.bin'
            scale = int(row['mV_per_div']), int(row['ms_per_div'])
            if key not in pending or scale != (50, 5) or row['trace'] != name:
                raise ValueError(f'Unexpected or duplicate trace for {key} in {folder}')
            pending.remove(key)
            data = (folder / 'readings' / name).read_bytes()
            if len(data) != _SAMPLES or 0 in data or 255 in data:
                raise ValueError(f'Incomplete or clipped trace in {name}')
            yield hz, data
    if pending:
        raise ValueError(f'Missing {len(pending)} block 1 traces in {folder}')


@lru_cache(maxsize=2)
def _basis(hz):
    return tuple((cos(tau*hz*i/_RATE), sin(tau*hz*i/_RATE)) for i in range(_SAMPLES))


def _refit(kept):
    """Solve for cosine, sine and a free DC offset on the retained time grid."""
    n = len(kept)
    if n < 3:
        raise ValueError('Too few samples for the sensitivity fit')
    x0, y0, z0 = (fsum(col)/n for col in zip(*kept))
    xx = yy = xy = xz = yz = 0.0
    for x, y, z in kept:
        x, y, z = x-x0, y-y0, z-z0
        xx += x*x
        yy += y*y
        xy += x*y
        xz += x*z
        yz += y*z
    det = xx*yy - xy*xy
    if det <= 0:
        raise ValueError('Singular sensitivity fit')
    a = (xz*yy-yz*xy)/det
    b = (yz*xx-xz*xy)/det
    return hypot(a, b)/sqrt(2)


def _trace(hz, data):
    # Exactly 6 or 60 cycles per trace. Direct Fourier projection on this
    # complete grid gives the least-squares sine with a constant offset.
    basis = _basis(hz)
    dc = sum(data)/_SAMPLES
    a = 2*fsum((z-dc)*x for z, (x, y) in zip(data, basis))/_SAMPLES
    b = 2*fsum((z-dc)*y for z, (x, y) in zip(data, basis))/_SAMPLES
    full = hypot(a, b)/sqrt(2)
    kept = []
    energy = 0.0
    for z, (x, y) in zip(data, basis):
        residual = z - dc - a*x - b*y
        energy += residual*residual
        if abs(residual) <= _LIMIT:
            kept.append((x, y, z))
    omitted = _SAMPLES - len(kept)
    # One mask only. If empty, the full fit is already the refit.
    trimmed = _refit(kept) if omitted else full
    if min(full, trimmed) <= 0:
        raise ValueError('The fitted tone must have positive RMS')
    return full, trimmed, energy, omitted


def noise_summary(folder: Path) -> dict:
    """Pool residual RMS and counts by tone. Report the separate refit minus full in dB."""
    fits = {hz: [] for hz in _STEPS}
    for hz, data in _records(folder):
        fits[hz].append(_trace(hz, data))
    summary = {}
    for hz, values in fits.items():
        summary[f'residual{hz}_codes'] = sqrt(mean(v[2] for v in values)/_SAMPLES)
        summary[f'over8_{hz}'] = sum(v[3] for v in values)
    for index, key in enumerate(('full_dB', 'trimmed_dB')):
        low, ref = (mean(v[index] for v in fits[hz]) for hz in (100, 1000))
        summary[key] = 20*log10(low/ref)
    summary['trim_shift_dB'] = summary['trimmed_dB'] - summary['full_dB']
    return summary
