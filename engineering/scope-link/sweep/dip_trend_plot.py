"""Render a ten-run Rigol CH2 trend from fitted block 1 results, entirely offline."""
import math
from pathlib import Path
import subprocess
import tempfile
from xml.sax.saxutils import escape


def _step(span, count):
    target = span / count
    unit = 10 ** math.floor(math.log10(target))
    return next(m * unit for m in (1, 2, 2.5, 4, 5, 10) if m * unit >= target)


def _ticks(values, count):
    # Reserve space above and below the points, including for a flat series.
    low, high = min(values), max(values)
    margin = max((high - low) * 0.10, 0.001)
    step = _step(high - low + 2 * margin, count)
    start, stop = math.floor((low - margin) / step), math.ceil((high + margin) / step)
    return [i * step for i in range(start, stop + 1)]


def _number(value, digits):
    return format(round(value, digits) or 0, f'.{digits}f').replace('-', '−')


def _draw(rows):
    if len(rows) != 10 or [r['run'] for r in rows] != list(range(1, 11)):
        raise ValueError('Expected runs 1 through 10 in order')
    times = [float(r['elapsed_min']) for r in rows]
    levels = [float(r['level_dB']) for r in rows]
    if not all(map(math.isfinite, times + levels)):
        raise ValueError('Run times and levels must be finite')
    if times[0] != 0 or any(a >= b for a, b in zip(times, times[1:])):
        raise ValueError('Elapsed minutes must start at zero and increase')

    def drift(key):
        values = [float(r[key]) for r in rows]
        if any(not math.isfinite(v) or v <= 0 for v in values):
            raise ValueError('Fitted RMS codes must be positive and finite')
        return [100 * (v / values[0] - 1) for v in values]

    a100, a1000 = drift('rms100'), drift('rms1000')
    bg, fg, soft, grid = '#0B1929', '#F4F8FF', '#B8CBDF', '#2A4258'
    first, second, tone, ref = '#50DFDA', '#FFAC73', '#E8A6FA', '#8CADF8'
    left, right = 155, 1178
    xs = [left + (right - left) * t / times[-1] for t in times]
    dt = _step(times[-1], 10)
    xticks = [i * dt for i in range(math.floor(times[-1] / dt) + 1)]
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1240" height="996" viewBox="0 0 1240 996">',
           f'<rect width="1240" height="996" fill="{bg}"/>']
    put = svg.append

    def text(x, y, label, size=19, color=soft, anchor='start', weight=400):
        put(f'<text x="{x}" y="{y}" font-family="Helvetica Neue,Arial,sans-serif" '
            f'font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">'
            f'{escape(str(label))}</text>')

    def line(x1, y1, x2, y2, color=grid, width=1, dash='none'):
        put(f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{color}" '
            f'stroke-width="{width}" stroke-dasharray="{dash}"/>')

    def marker(x, y, color, diamond=False):
        if diamond:
            put(f'<path d="M{x} {y-8}l8 8 -8 8 -8 -8Z" fill="{color}" stroke="{bg}" stroke-width="1.5"/>')
        else:
            put(f'<circle cx="{x}" cy="{y}" r="6" fill="{bg}" stroke="{color}" stroke-width="3"/>')

    def axes(top, bottom, values, divisions):
        ticks = _ticks(values, divisions)
        precision = max(0, math.ceil(-math.log10(ticks[1] - ticks[0])) + 1)

        def y(v):
            return top + (bottom - top) * (ticks[-1] - v) / (ticks[-1] - ticks[0])

        put(f'<rect x="{xs[4]}" y="{top}" width="{xs[5]-xs[4]}" height="{bottom-top}" fill="#12273C"/>')
        for t in xticks:
            x = left + (right - left) * t / times[-1]
            line(x, top, x, bottom)
            text(x, bottom + 26, f'{t:g}', 18, soft, 'middle')
        for v in ticks:
            line(left, y(v), right, y(v), '#65819B' if v == 0 else grid, 1.5 if v == 0 else 1)
            text(left - 18, y(v) + 6, _number(v, precision), 18, soft, 'end')
        return y

    def series(ys, colors, diamonds):
        for i in range(1, 10):
            split = i == 5
            line(xs[i-1], ys[i-1], xs[i], ys[i], soft if split and colors[4] != colors[5] else colors[i],
                 2 if split else 3, '7 6' if split else 'none')
        for x, y, color, diamond in zip(xs, ys, colors, diamonds):
            marker(x, y, color, diamond)

    text(45, 54, '100 Hz level over ten runs', 38, fg, weight=700)
    text(1194, 52, 'Rigol CH2   →   Siglent CH1', 24, first, 'end', 600)
    text(47, 91, 'Rigol DG1022     ·     Siglent SDS1062CM     ·     200 mVpp sine     ·     Block 1     ·     50 mV/div     ·     5 ms/div', 20)
    line(46, 112, 1194, 112)
    text(46, 153, '100 Hz relative to 1 kHz (dB)', 25, fg, weight=600)
    marker(884, 146, first)
    text(902, 152, 'Runs 1–5', 19, first, weight=600)
    marker(1047, 146, second, True)
    text(1066, 152, 'Runs 6–10', 19, second, weight=600)
    line(48, 184, 93, 184, soft, 2, '7 6')
    text(105, 190, f'Run 5 to run 6    ·    {times[5]-times[4]:.2f} min between starts', 18)
    text(1194, 190, 'Elapsed minutes from the start of run 1', 18, soft, 'end')
    y1 = axes(250, 485, levels, 6)
    colors = [first] * 5 + [second] * 5
    series([y1(v) for v in levels], colors, [False] * 5 + [True] * 5)

    # Use a second label row when closely spaced runs share the same minute.
    last = [-math.inf] * 2
    for i, (x, color) in enumerate(zip(xs, colors)):
        lane = 0 if x - last[0] > 29 else 1
        if x - last[lane] > 29:
            text(x, 237 - 21 * lane, i + 1, 16, color, 'middle', 700)
            last[lane] = x

    text(46, 565, 'Fitted RMS change from run 1 (%)', 24, fg, weight=600)
    marker(884, 558, tone)
    text(902, 565, '100 Hz', 19, tone, weight=600)
    marker(1047, 558, ref, True)
    text(1066, 565, '1 kHz', 19, ref, weight=600)
    y2 = axes(590, 742, a100 + a1000, 4)
    series([y2(v) for v in a100], [tone] * 10, [False] * 10)
    series([y2(v) for v in a1000], [ref] * 10, [True] * 10)
    text((left + right) / 2, 798, 'Elapsed time (min)', 18, soft, 'middle')

    line(46, 818, 1194, 818)
    text(46, 852, 'Run', 18, fg, weight=600)
    text(46, 887, 'Start (min)', 18)
    text(46, 922, 'Level (dB)', 18)
    for i, (t, level, color) in enumerate(zip(times, levels, colors)):
        x = 211 + 99 * i + (37 if i >= 5 else 0)
        text(x, 852, i + 1, 19, color, 'middle', 700)
        text(x, 887, _number(t, 2), 18, soft, 'middle')
        text(x, 922, _number(level, 4), 19, fg, 'middle', 600)
    line(675, 835, 675, 930)
    text(46, 970, 'Each run uses its own 1 kHz reference. Each RMS trace uses its own run 1 value as the baseline.', 18)
    return ''.join(svg + ['</svg>']).encode('utf-8')


def publish(rows, dest):
    """Write trend.png atomically. The caller supplies ordered runs and fitted levels."""
    source = _draw(rows)
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest) as scratch:
        out = Path(scratch) / 'trend.png'
        subprocess.run(['rsvg-convert', '--width', '1860', '-o', str(out)], input=source, check=True)
        return out.replace(dest / 'trend.png')
