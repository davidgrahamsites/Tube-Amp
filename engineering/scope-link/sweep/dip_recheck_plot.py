"""Plot 15 completed Rigol CH2 passes from archived block 1 results."""
import math
from pathlib import Path
import subprocess
import tempfile
from xml.sax.saxutils import escape

if __package__:
    from .dip_trend_plot import _number, _ticks
else:
    from dip_trend_plot import _number, _ticks


def _draw(rows):
    if [r['run'] for r in rows] != list(range(1, 16)):
        raise ValueError('Expected passes 1 through 15 in order')
    times = [float(r['elapsed_min']) for r in rows]
    levels = [float(r['level_dB']) for r in rows]
    if not all(map(math.isfinite, times + levels)):
        raise ValueError('Times and levels must be finite')
    if times[0] != 0 or any(x >= y for x, y in zip(times, times[1:])):
        raise ValueError('Elapsed minutes must start at zero and increase')

    bg, fg, soft, grid = '#0B1929', '#F4F8FF', '#B8CBDF', '#2A4258'
    batches = ('#50DFDA', '#FFAC73', '#D4B1FF')
    accent = batches[2]
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1320" height="1100" viewBox="0 0 1320 1100">',
           f'<rect width="1320" height="1100" fill="{bg}"/>']
    put = svg.append

    def text(x, y, label, size=19, color=soft, anchor='start', weight=400):
        put(f'<text x="{x}" y="{y}" font-family="Helvetica Neue,Arial,sans-serif" '
            f'font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">'
            f'{escape(str(label))}</text>')

    def line(x1, y1, x2, y2, color=grid, width=1, dash='none'):
        put(f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{color}" '
            f'stroke-width="{width}" stroke-dasharray="{dash}"/>')

    def marker(x, y, batch):
        color = batches[batch]
        if batch == 0:
            put(f'<circle cx="{x}" cy="{y}" r="6" fill="{bg}" stroke="{color}" stroke-width="3"/>')
        elif batch == 1:
            put(f'<path d="M{x} {y-9}l9 9 -9 9 -9 -9Z" fill="{color}" stroke="{bg}" stroke-width="2"/>')
        else:
            put(f'<rect x="{x-7}" y="{y-7}" width="14" height="14" rx="2" fill="{color}" '
                f'stroke="{bg}" stroke-width="2"/>')

    def scale(top, bottom, values, divisions, segments):
        ticks = _ticks(values, divisions)
        step = ticks[1] - ticks[0]
        digits = next(d for d in range(10) if math.isclose(step, round(step, d)))

        def y(v):
            return top + (bottom - top) * (ticks[-1] - v) / (ticks[-1] - ticks[0])

        for v in ticks:
            for x1, x2 in segments:
                line(x1, y(v), x2, y(v), '#65819B' if v == 0 else grid)
            text(segments[0][0] - 18, y(v) + 6, _number(v, digits), 18, soft, 'end')
        return y

    def series(start, xs, y):
        for j in range(1, len(xs)):
            i = start + j
            if i == 10:  # No interpolated line across the axis break.
                continue
            if i == 5:
                line(xs[j-1], y(levels[i-1]), xs[j], y(levels[i]), soft, 2, '7 6')
            else:
                line(xs[j-1], y(levels[i-1]), xs[j], y(levels[i]), batches[i//5], 3)
        for i, x in enumerate(xs, start):
            marker(x, y(levels[i]), i//5)

    text(45, 54, '100 Hz level over 15 passes', 38, fg, weight=700)
    text(1274, 52, 'Rigol CH2   →   Siglent CH1', 24, batches[0], 'end', 600)
    text(47, 91, 'Rigol DG1022     ·     Siglent SDS1062CM     ·     200 mVpp sine     ·     Block 1     ·     50 mV/div     ·     5 ms/div', 20)
    line(46, 112, 1274, 112)
    text(46, 153, '100 Hz relative to 1 kHz (dB)', 25, fg, weight=600)
    for k, color in enumerate(batches):
        x = 762 + 177 * k
        marker(x, 146, k)
        text(x+17, 152, f'Passes {5*k+1}–{5*k+5}', 19, color, weight=600)

    # Plot at the same number of pixels per elapsed minute on both sides.
    left, right, blank = 138, 1248, 204
    top, bottom = 212, 462
    gap = times[10] - times[9]
    rate = (right - left - blank) / (times[9] + times[14] - times[10])
    xs = [left + rate*t for t in times[:10]] + [right - rate*(times[14]-t) for t in times[10:]]
    center = (xs[9] + xs[10]) / 2
    y = scale(top, bottom, levels, 7, [(left, xs[9]), (xs[10], right)])
    for i, x in enumerate(xs):
        line(x, top, x, bottom)
        text(x, top-15, i+1, 17, batches[i//5], 'middle', 700)
        text(x, bottom+27, _number(times[i], 1), 16, soft, 'middle')
    series(0, xs, y)
    for y0 in (top, bottom):
        for offset in (-6, 6):
            x = center + offset
            line(x-4, y0+9, x+4, y0-9, soft, 3)
    text(center, 288, 'Time break', 19, soft, 'middle', 600)
    text(center, 329, f'{gap:.2f} min', 26, fg, 'middle', 700)
    text(center, 360, 'between starts', 17, soft, 'middle')
    text(center, 386, 'of passes 10 and 11', 17, soft, 'middle')
    text(693, 521, 'Elapsed minutes from the start of pass 1', 18, soft, 'middle')
    line(46, 541, 1274, 541)

    # The detail panel rescales both axes. Its numbers use the original dB values.
    text(46, 581, 'Passes 11–15', 25, accent, weight=600)
    text(251, 581, '100 Hz relative to 1 kHz (dB)', 21, fg, weight=600)
    zoom = [left + 708 * (t-times[10]) / (times[14]-times[10]) for t in times[10:]]
    yz = scale(616, 767, levels[10:], 4, [(left, zoom[-1])])
    for i, x in enumerate(zoom, 10):
        line(x, 616, x, 767)
        text(x, 795, f'Pass {i+1}', 18, accent, 'middle', 600)
        text(x, 819, f'{times[i]-times[10]:.2f} min', 17, soft, 'middle')
    series(10, zoom, yz)
    line(911, 589, 911, 819)
    delta = levels[14] - levels[10]
    sign = '+' if round(delta, 4) > 0 else ''
    text(957, 631, 'Pass 15 minus pass 11', 19)
    text(957, 673, f'{sign}{_number(delta, 4)} dB', 32, fg, weight=600)
    text(957, 735, 'Highest minus lowest', 19)
    spread = max(levels[10:]) - min(levels[10:])
    text(957, 777, f'{_number(spread, 4)} dB', 32, fg, weight=600)

    line(46, 846, 1274, 846)
    for k, color in enumerate(batches):
        x = 48 + 422 * k
        if k:
            line(x-21, 867, x-21, 1042)
        text(x, 882, 'Pass', 18, color, weight=600)
        text(x+206, 882, 'Start (min)', 18, soft, 'end', 600)
        text(x+373, 882, 'Level (dB)', 18, soft, 'end', 600)
        for j in range(5):
            i = 5*k+j
            line_y = 914 + j*31
            text(x, line_y, i+1, 19, color, weight=600)
            text(x+206, line_y, _number(times[i], 2), 19, soft, 'end')
            text(x+373, line_y, _number(levels[i], 4), 20, fg, 'end', 600)
    text(47, 1081, 'Start times in the table are relative to pass 1. Each pass uses its own 1 kHz reference.', 18)
    return ''.join(svg + ['</svg>']).encode('utf-8')


def publish(rows, dest):
    """Save recheck.png atomically and return its path."""
    source = _draw(rows)
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest) as scratch:
        out = Path(scratch) / 'recheck.png'
        subprocess.run(['rsvg-convert', '--width', '1980', '-o', str(out)], input=source, check=True)
        return out.replace(dest / 'recheck.png')
