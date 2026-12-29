"""Compare four direct CH1 sweeps with an earlier run. Changes are new mean minus prior."""
import argparse
import csv
import math
import subprocess
import tempfile
from pathlib import Path
from statistics import mean
from xml.sax.saxutils import escape

FREQUENCIES = (20, 25, 31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400,
               500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000,
               6300, 8000, 10000, 12500, 16000, 20000)


def read_sweep(path):
    """Use the three measurements so a rounded CSV mean cannot bias the difference."""
    data = {}
    with path.open(encoding='utf-8-sig', newline='') as stream:
        for line, row in enumerate(csv.DictReader(stream), 2):
            try:
                hz = float(row['rigol_Hz'])
                measured = [float(row[f'scope{i}_Hz']) for i in (1, 2, 3)]
                levels = [float(row[f'Vpp{i}_mV']) for i in (1, 2, 3)]
                average = float(row['mean_mVpp'])
                rms = float(row['raw_RMS_dB_re_1kHz'])
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f'{path} line {line} has missing or invalid data') from exc
            if hz not in FREQUENCIES or hz in data:
                raise ValueError(f'{path} line {line} has an unexpected or repeated frequency')
            if not all(abs(f / hz - 1) < 0.01 for f in measured):
                raise ValueError(f'{path} has a frequency mismatch at {hz:g} Hz')
            if not all(math.isfinite(v) and v > 0 for v in levels) or not math.isfinite(rms):
                raise ValueError(f'{path} has invalid voltages or RMS at {hz:g} Hz')
            if not math.isclose(average, mean(levels), rel_tol=0, abs_tol=0.00051):
                raise ValueError(f'{path} has an inconsistent mean at {hz:g} Hz')
            data[hz] = mean(levels), rms
    missing = set(FREQUENCIES) - data.keys()
    if missing:
        raise ValueError(f'{path} is missing frequencies in Hz {sorted(missing)}')
    return data


def compare(prior, repeats):
    """Spread excludes the prior run. Normalize each RMS series at its own 1 kHz."""
    reference = mean(run[1000][0] for run in repeats)
    for hz in FREQUENCIES:
        base, prior_rms = prior[hz]
        levels = [run[hz][0] for run in repeats]
        low, high, average = min(levels), max(levels), mean(levels)
        prior_db = 20 * math.log10(base / prior[1000][0])
        new_db = 20 * math.log10(average / reference)
        raw_db = [run[hz][1] for run in repeats]
        yield dict(rigol_Hz=hz, prior_mean_mVpp=base,
                   **{f'run{i}_mean_mVpp': v for i, v in enumerate(levels, 1)},
                   min_mVpp=low, max_mVpp=high, mean_mVpp=average,
                   spread_mVpp=high-low, spread_dB=20 * math.log10(high/low),
                   delta_to_prior_mVpp=average-base, delta_to_prior_dB=20 * math.log10(average/base),
                   prior_dB_re_1kHz=prior_db, mean_dB_re_1kHz=new_db,
                   delta_dB_re_1kHz=new_db-prior_db, prior_raw_RMS_dB_re_1kHz=prior_rms,
                   **{f'run{i}_raw_RMS_dB_re_1kHz': v for i, v in enumerate(raw_db, 1)},
                   spread_raw_RMS_dB=max(raw_db)-min(raw_db))


def draw(rows):
    bg, fg, muted = '#0a1929', '#f1f7fc', '#b8cada'
    first, repeat, target = '#51e2db', '#ffac77', '#b9c5d4'
    grid, zero = '#263e53', '#8199af'
    left, right = 92, 1170
    levels = [v for r in rows for v in (r['prior_mean_mVpp'], r['min_mVpp'], r['max_mVpp'])] + [200]
    step = max(2, math.ceil((max(levels)-min(levels)) / 6))
    low = step * math.floor(min(levels)/step) - step
    high = step * math.ceil(max(levels)/step) + step
    peak = max(r['spread_mVpp'] for r in rows)
    bound = max(2, 2 * math.ceil(peak / 2))
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1230" height="736" viewBox="0 0 1230 736">',
           f'<rect width="1230" height="736" fill="{bg}"/>']
    put = svg.append

    def x(hz):
        return left + (right-left) * math.log10(hz/20) / 3

    def y(level):
        return 151 + (high-level)*287/(high-low)

    def spread(value):
        return 635 - 120 * value / bound

    def label(a, b, value, size=19, color=muted, anchor='start', weight=400):
        put(f'<text x="{a}" y="{b}" font-family="Helvetica Neue,Arial,sans-serif" '
            f'font-size="{size}" fill="{color}" text-anchor="{anchor}" '
            f'font-weight="{weight}">{escape(str(value))}</text>')

    def line(a, b, c, d, color=grid, width=1, dash='none'):
        put(f'<line x1="{a}" y1="{b}" x2="{c}" y2="{d}" stroke="{color}" '
            f'stroke-width="{width}" stroke-dasharray="{dash}"/>')

    def ring(a, b):
        put(f'<circle cx="{a}" cy="{b}" r="7.5" fill="{bg}" stroke="{first}" stroke-width="2.8"/>')

    def diamond(a, b):
        put(f'<path d="M {a} {b-5} l 5 5 -5 5 -5 -5 Z" fill="{repeat}"/>')

    def whisker(xx, top, bottom):
        if top != bottom:
            line(xx, top, xx, bottom, repeat, 2.4)
            for end in (top, bottom):
                line(xx-6, end, xx+6, end, repeat, 2.4)

    label(50, 49, 'Direct BNC sweep   ·   Four repeats', 34, fg, weight=700)
    label(right, 47, '20 Hz – 20 kHz', 25, first, 'end', 600)
    label(50, 83, 'Rigol DG1022 CH1  →  Siglent SDS1062CM CH1     ·     31 frequencies     ·     3 readings per point in each run', 20)
    label(50, 129, 'Mean voltage (mVpp)', 20, fg, weight=600)
    line(306, 122, 344, 122, first, 3)
    ring(325, 122)
    label(357, 129, 'Prior run', color=fg)
    line(499, 122, 537, 122, repeat, 2.5, '7 5')
    diamond(518, 122)
    label(549, 129, 'Four-run mean', color=fg)
    whisker(746, 111, 133)
    label(763, 129, 'Min–max', color=fg)
    line(895, 122, 935, 122, target, 2, '4 6')
    label(948, 129, 'Rigol setting  200 mVpp', color=fg)
    label(50, 488, 'Spread across the four repeats (mVpp)', 20, fg, weight=600)
    label(right, 488, f'Largest spread   {peak:.2f} mVpp', 19, fg, 'end')

    for hz in (20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000):
        line(x(hz), 151, x(hz), 438)
        line(x(hz), 515, x(hz), 635)
        label(x(hz), 668, hz if hz < 1000 else f'{hz//1000}k', color=fg, anchor='middle')
    for v in range(low, high+1, step):
        line(left, y(v), right, y(v))
        label(left-17, y(v)+6, v, anchor='end')
    line(left, y(200), right, y(200), target, 2, '4 6')
    for v in (0, bound//2, bound):
        line(left, spread(v), right, spread(v), zero if v == 0 else grid, 1.6)
        label(left-17, spread(v)+6, v, anchor='end')

    for field, color, width, dash in [('prior_mean_mVpp', first, 4, 'none'),
                                       ('mean_mVpp', repeat, 2.8, '8 6')]:
        path = ' '.join(f'{x(r["rigol_Hz"]):.2f},{y(r[field]):.2f}' for r in rows)
        put(f'<polyline points="{path}" stroke="{color}" stroke-width="{width}" '
            f'stroke-dasharray="{dash}" fill="none" stroke-linejoin="round"/>')
    for r in rows:
        xx = x(r['rigol_Hz'])
        ring(xx, y(r['prior_mean_mVpp']))
        whisker(xx, y(r['max_mVpp']), y(r['min_mVpp']))
        diamond(xx, y(r['mean_mVpp']))
        d = r['spread_mVpp']
        if d:
            line(xx, spread(0), xx, spread(d), repeat, 11)
        else:
            put(f'<circle cx="{xx}" cy="{spread(0)}" r="3.5" fill="{fg}"/>')
    label((left+right)/2, 709, 'Generator frequency (Hz)   ·   Logarithmic scale', 19, anchor='middle')
    put('</svg>')
    return ''.join(svg).encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prior', type=Path)
    parser.add_argument('repeats', nargs=4, type=Path)
    parser.add_argument('output_directory', type=Path)
    args = parser.parse_args()
    try:
        rows = list(compare(read_sweep(args.prior), [read_sweep(p) for p in args.repeats]))
    except ValueError as exc:
        parser.error(str(exc))
    out = args.output_directory
    out.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=out) as stage:
        image = Path(stage)/'comparison.png'
        table = Path(stage)/'comparison.csv'
        subprocess.run(['rsvg-convert', '--width', '1845', '-o', str(image)], input=draw(rows), check=True)
        with table.open('w', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            for row in rows:
                writer.writerow({key: round(v, 6) for key, v in row.items()})
        for product in (image, table):
            product.replace(out/product.name)


if __name__ == '__main__':
    main()
