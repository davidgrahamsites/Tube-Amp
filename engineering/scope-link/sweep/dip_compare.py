"""Compare six fitted dip tables. CH1 and CH2 denote the Rigol outputs throughout."""
import argparse
import csv
import math
from pathlib import Path
from statistics import mean
import subprocess
import tempfile
from xml.sax.saxutils import escape

from dip_analysis import ratio


# FB-361. Keep the two 50 mV/div, 5 ms/div groups separate for the return check.
PLAN = {
    1: (50, 5, [1000, 80, 90, 100, 110, 125, 160, 1000, 100]),
    2: (100, 5, [100, 1000, 125, 80, 100, 1000]),
    3: (50, 5, [1000, 100]),
    4: (50, 10, [100, 1000, 125, 80, 1000, 100]),
}
RUNS = range(1, 6)


def load_fit(path):
    """Accept exactly the three settled measurements at each of the 23 steps."""
    expected = {(b, step, mv, ms, hz, n)
                for b, (mv, ms, tones) in PLAN.items()
                for step, hz in enumerate(tones, 1) for n in range(1, 4)}
    traces = set()
    codes = {}
    with path.open(encoding='utf-8-sig', newline='') as stream:
        for line, row in enumerate(csv.DictReader(stream), 2):
            try:
                key = tuple(int(row[k]) for k in ('block', 'step', 'mV_per_div', 'ms_per_div', 'Hz', 'read'))
                level, error = float(row['RMS_codes']), float(row['residual_codes'])
                name = row['trace']
            except (TypeError, ValueError, KeyError) as exc:
                raise ValueError(f'{path} line {line} has missing or invalid fields') from exc
            if key not in expected or not name or name in traces or 'rejected' in name:
                raise ValueError(f'{path} line {line} has a duplicate or unexpected acquisition')
            if not math.isfinite(level) or level <= 0 or not 0 <= error <= 0.08 * level:
                raise ValueError(f'{path} line {line} has invalid RMS or residual')
            expected.remove(key)
            traces.add(name)
            codes[key] = level
    if expected:
        raise ValueError(f'{path} lacks {len(expected)} readings')
    return codes


def levels(codes):
    """Normalize each frequency to 1 kHz within the same run and scope setting."""
    batches = {}
    for (block, _, _, _, hz, _), value in codes.items():
        batches.setdefault((block, hz), []).append(value)
    return {key: ratio(mean(values), mean(batches[key[0], 1000]))
            for key, values in batches.items()}


def compare(reference, repeats):
    if len(repeats) != 5:
        raise ValueError('Supply five complete Rigol CH2 runs')
    tables = [load_fit(path) for path in [reference, *repeats]]
    if any(table in tables[:i] for i, table in enumerate(tables)):
        raise ValueError('Duplicate fitted data. Check that each file represents a distinct run.')
    first, *series = [levels(table) for table in tables]
    rows = []
    for block, hz in sorted(first):
        mv, ms, tones = PLAN[block]
        base = first[block, hz]
        values = [run[block, hz] for run in series]
        avg = mean(values)
        rows.append(dict(block=block, mV_per_div=mv, ms_per_div=ms, Hz=hz,
                         reads_per_run=3 * tones.count(hz), ref_reads_per_run=3 * tones.count(1000),
                         CH1_dB=base,
                         **{f'CH2_{i}_dB': v for i, v in enumerate(values, 1)},
                         **{f'delta_{i}_dB': v - base for i, v in enumerate(values, 1)},
                         CH2_mean_dB=avg, delta_dB=avg - base,
                         CH2_min_dB=min(values), CH2_max_dB=max(values),
                         CH2_spread_dB=max(values) - min(values)))
    return rows


def axis(low, high):
    """Choose a common readable grid including the 0 dB reference."""
    spacing = (high - low) / 5
    power = 10 ** math.floor(math.log10(spacing))
    step = next(n * power for n in (1, 2, 2.5, 4, 5, 10) if n * power >= spacing)
    lo = math.floor(low / step)
    hi = math.ceil(high / step)
    return [step * i for i in range(lo, hi + 1)]


def draw(rows):
    points = [r for r in rows if r['block'] == 1 and r['Hz'] != 1000]
    levels100 = [r for r in rows if r['Hz'] == 100]
    a = levels100[0]
    bg, fg, soft, grid = '#0B1929', '#F4F8FF', '#B8CBDF', '#2A4258'
    ch1, ch2, individual = '#50DFDA', '#FFAC73', '#8CADF8'
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1240" height="864" viewBox="0 0 1240 864">',
           f'<rect width="1240" height="864" fill="{bg}"/>']
    put = svg.append

    def text(x, y, label, size=19, color=soft, anchor='start', bold=400):
        put(f'<text x="{x}" y="{y}" font-family="Helvetica Neue,Arial,sans-serif" '
            f'font-size="{size}" font-weight="{bold}" fill="{color}" text-anchor="{anchor}">'
            f'{escape(str(label))}</text>')

    def line(x1, y1, x2, y2, color=grid, width=1, dash='none'):
        put(f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{color}" '
            f'stroke-width="{width}" stroke-dasharray="{dash}"/>')

    def ring(x, y):
        put(f'<circle cx="{x}" cy="{y}" r="9" stroke="{ch1}" stroke-width="3" fill="none"/>')

    def diamond(x, y):
        put(f'<path d="M{x} {y-6}l6 6 -6 6 -6 -6Z" fill="{ch2}"/>')

    def number(value, signed=False):
        value = round(value, 4) or 0.0
        return format(value, '+.4f' if signed else '.4f').replace('-', '−')

    text(46, 55, 'Rigol channel comparison', 38, fg, bold=700)
    text(1193, 53, '100 Hz dip test', 26, ch1, 'end', 600)
    text(47, 91, 'Rigol DG1022   →   Siglent SDS1062CM CH1     ·     200 mVpp sine     ·     0 V offset     ·     High Z', 21)
    line(47, 113, 1193, 113)
    text(47, 154, 'Level relative to 1 kHz (dB)', 24, fg, bold=600)
    text(810, 154, '50 mV/div   ·   5 ms/div', 19, soft, 'end')
    ring(59, 190)
    text(80, 196, 'CH1 reference', 19, ch1)
    line(263, 190, 304, 190, individual, 2)
    text(316, 196, 'CH2 runs 1–5', 19, individual)
    line(501, 190, 543, 190, ch2, 2.5, '7 5')
    diamond(522, 190)
    text(555, 196, 'CH2 mean', 19, ch2)

    data = [r[f] for r in points for f in ('CH1_dB', 'CH2_min_dB', 'CH2_max_dB')]
    ticks = axis(min(0, min(data)), max(0, max(data)))
    x = lambda hz: 119 + (hz - 80) * (681 / 80)
    y = lambda db: 472 - (db - ticks[0]) * 236 / (ticks[-1] - ticks[0])
    for r in points:
        u = x(r['Hz'])
        line(u, 236, u, 472)
        text(u, 507, r['Hz'], 19, fg, 'middle')
    text(461, 540, 'Generator frequency (Hz)', 19, soft, 'middle')
    for v in ticks:
        line(119, y(v), 800, y(v), '#637C96' if v == 0 else grid, 1.5)
        text(104, y(v) + 6, f'{v:.2f}'.replace('-', '−'), 18, soft, 'end')

    def curve(field, color, width, dash='none'):
        path = ' '.join(f'{x(r["Hz"])},{y(r[field])}' for r in points)
        put(f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="{width}" '
            f'stroke-dasharray="{dash}" stroke-linejoin="round"/>')

    curve('CH1_dB', ch1, 4)
    for i in RUNS:
        curve(f'CH2_{i}_dB', individual, 1.7)
    curve('CH2_mean_dB', ch2, 2.8, '8 5')
    for r in points:
        ring(x(r['Hz']), y(r['CH1_dB']))
        diamond(x(r['Hz']), y(r['CH2_mean_dB']))

    put('<rect x="854" y="132" width="340" height="406" rx="16" fill="#12283D"/>')
    text(880, 172, '100 Hz at 50 mV/div', 23, fg, bold=600)
    text(880, 201, 'First 5 ms/div block   ·   dB', 18)
    line(880, 218, 1169, 218)
    for i, (label, field, color) in enumerate(
            [('CH1 reference', 'CH1_dB', ch1)] +
            [(f'CH2 run {j}', f'CH2_{j}_dB', fg) for j in RUNS]):
        baseline = 249 + i * 36
        text(880, baseline, label, 19, color)
        text(1168, baseline, number(a[field]), 21, color, 'end', 500)
    line(880, 449, 1169, 449)
    text(880, 482, 'CH2 mean', 20, ch2, bold=600)
    text(1168, 482, number(a['CH2_mean_dB']), 21, ch2, 'end', 600)
    text(880, 516, 'CH2 spread', 18)
    text(1168, 516, number(a['CH2_spread_dB']), 19, soft, 'end')

    line(47, 564, 1193, 564)
    text(47, 602, '100 Hz across all four settings', 25, fg, bold=600)
    text(1193, 602, 'Difference = CH2 mean minus CH1', 19, soft, 'end')
    for u, label in [(47, 'Block'), (278, 'mV/div'), (426, 'ms/div'), (633, 'CH1 (dB)'),
                     (876, 'CH2 mean (dB)'), (1193, 'Difference (dB)')]:
        text(u, 642, label, 18, soft, 'start' if u == 47 else 'end', 500)
    for i, r in enumerate(levels100):
        baseline = 682 + i * 37
        line(47, baseline - 26, 1193, baseline - 26)
        text(47, baseline, ['1', '2', '3 · Return', '4'][i], 19, fg)
        text(278, baseline, r['mV_per_div'], 20, fg, 'end')
        text(426, baseline, r['ms_per_div'], 20, fg, 'end')
        text(633, baseline, number(r['CH1_dB']), 21, ch1, 'end', 500)
        text(876, baseline, number(r['CH2_mean_dB']), 21, ch2, 'end', 500)
        text(1193, baseline, number(r['delta_dB'], True), 21, fg, 'end', 500)
    text(47, 841, 'Each run uses its own 1 kHz reference in each block. Spread is the highest minus the lowest of the five CH2 levels.', 17)
    put('</svg>')
    return ''.join(svg).encode()


def publish(rows, dest):
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest) as stage:
        image = Path(stage) / 'comparison.png'
        table = Path(stage) / 'comparison.csv'
        subprocess.run(['rsvg-convert', '--width', '1860', '-o', str(image)], input=draw(rows), check=True)
        with table.open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            for row in rows:
                w.writerow({k: round(v, 9) for k, v in row.items()})
        for path in (image, table):
            path.replace(dest / path.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ch1', type=Path)
    parser.add_argument('ch2', type=Path, nargs=5)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    try:
        rows = compare(args.ch1, args.ch2)
        publish(rows, args.output)
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()

