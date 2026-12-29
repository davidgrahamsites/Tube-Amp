"""FB-371. Compare Siglent inputs with the Rigol source fixed at CH1."""
import math
from pathlib import Path
from statistics import mean
import subprocess
import tempfile
from xml.sax.saxutils import escape

if __package__:
    from .dip_ports_plot import FREQUENCIES
    from .dip_trend_plot import _number, _ticks
else:
    from dip_ports_plot import FREQUENCIES
    from dip_trend_plot import _number, _ticks


def _series(rows, *, partial=False):
    if partial and not 11 <= len(rows) <= 14:
        raise ValueError('A paused comparison needs one to four passes in set two')
    expected = [(1, n) for n in range(1, 6)] + [(2, n) for n in range(1, len(rows)-4 if partial else 11)]
    if [(r['scope'], r['run']) for r in rows] != expected:
        raise ValueError('Expected Siglent CH1 passes 1–5 followed by CH2 passes 1–10')
    for row in rows:
        response = row['response']
        if set(response) != set(FREQUENCIES):
            raise ValueError('Each pass needs all six first-group frequencies')
        if not all(math.isfinite(v) for v in [row['level_dB'], *response.values()]):
            raise ValueError('All levels must be finite')
        if not math.isclose(row['level_dB'], response[100], abs_tol=1e-6):
            raise ValueError('100 Hz level differs from its first-group response')
    groups = [rows[:5], rows[5:10], rows[10:]]
    levels = [[r['level_dB'] for r in group] for group in groups]
    spectra = [[mean(r['response'][hz] for r in group) for hz in FREQUENCIES]
               for group in groups]
    return levels, spectra


def _draw(rows, *, partial=False, restart=None):
    levels, spectra = _series(rows, partial=partial)
    bg, fg, soft, grid = '#0B1929', '#F4F8FF', '#B8CBDF', '#2A4258'
    colors = ('#50DFDA', '#D4B1FF', '#FFAC73')
    labels = ('Siglent CH1   ·   1–5', 'Siglent CH2   ·   1–5', 'Siglent CH2   ·   6–10')
    short = ('CH1   1–5', 'CH2   1–5', 'CH2   6–10')
    if partial:
        end = len(rows) - 5
        label = '6 only' if end == 6 else f'6–{end}'
        labels = (*labels[:2], f'Siglent CH2   ·   {label}')
        short = (*short[:2], f'CH2   {label}')
    dashes = ('none', '10 6', '3 5')
    left, right = 226, 836
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1420" height="1040" viewBox="0 0 1420 1040">',
           f'<rect width="1420" height="1040" fill="{bg}"/>']
    put = svg.append

    def text(x, y, label, size=19, color=soft, anchor='start', weight=400):
        put(f'<text x="{x}" y="{y}" font-family="Helvetica Neue,Arial,sans-serif" '
            f'font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">'
            f'{escape(str(label))}</text>')

    def line(x1, y1, x2, y2, color=grid, width=1, dash='none'):
        put(f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{color}" '
            f'stroke-width="{width}" stroke-dasharray="{dash}"/>')

    def marker(x, y, group):
        # Nest the symbols so that coincident levels still show all three sets.
        color = colors[group]
        if group == 0:
            put(f'<circle cx="{x}" cy="{y}" r="11" fill="{bg}" stroke="{color}" stroke-width="3"/>')
        elif group == 1:
            put(f'<path d="M{x} {y-8}l8 8 -8 8 -8 -8Z" fill="{bg}" stroke="{color}" stroke-width="2.5"/>')
        else:
            put(f'<circle cx="{x}" cy="{y}" r="4.5" fill="{color}" stroke="{bg}" stroke-width="1"/>')

    def plot(xs, data, top, bottom, divisions):
        ticks = _ticks([value for group in data for value in group], divisions)
        step = ticks[1] - ticks[0]
        digits = next(d for d in range(10) if math.isclose(step, round(step, d)))

        def y(v):
            return top + (bottom - top)*(ticks[-1] - v)/(ticks[-1] - ticks[0])

        for v in ticks:
            line(left, y(v), right, y(v), '#65819B' if v == 0 else grid)
            text(left-28, y(v)+6, _number(v, digits), 19, soft, 'end')
        for x in xs:
            line(x, top, x, bottom)
        for values, color, dash in zip(data, colors, dashes):
            coords = ' '.join(f'{x},{y(v)}' for x, v in zip(xs, values))
            put(f'<polyline points="{coords}" stroke="{color}" stroke-width="3" '
                f'fill="none" stroke-dasharray="{dash}"/>')
        for group, values in enumerate(data):
            for x, v in zip(xs, values):
                marker(x, y(v), group)

    text(45, 55, 'Siglent input comparison' + ('   /   Paused' if partial else ''), 38, fg, weight=700)
    text(1374, 53, 'Rigol DG1022 CH1   →   Siglent SDS1062CM', 24, fg, 'end', 600)
    text(47, 92, '200 mVpp sine     ·     50 mV/div     ·     5 ms/div     ·     First group of each pass     ·     Rigol CH1 used throughout', 20)
    line(46, 114, 1374, 114)
    text(46, 156, '100 Hz relative to 1 kHz (dB)', 25, fg, weight=600)
    for i, x in enumerate((473, 776, 1079)):
        line(x, 149, x+56, 149, colors[i], 3, dashes[i])
        marker(x+28, 149, i)
        text(x+71, 156, labels[i], 20, colors[i], weight=600)

    order_x = [left + (right-left)*j/4 for j in range(5)]
    plot(order_x, levels, 194, 443, 6)
    text(46, 480, 'Pass in set', 19)
    for j, x in enumerate(order_x):
        text(x, 480, j+1, 19, soft, 'middle', 600)
    for i, group in enumerate(levels):
        y = 519+i*35
        text(46, y, short[i], 19, colors[i], weight=600)
        for x, value in zip(order_x, group):
            text(x, y, _number(value, 5), 20, colors[i], 'middle', 600)

    line(920, 194, 920, 594)
    text(973, 218, 'Levels at 100 Hz' if partial else 'Five-pass means at 100 Hz', 24, fg, weight=600)
    for i, group in enumerate(levels):
        y = 274+i*111
        text(973, y, labels[i], 21, colors[i], weight=600)
        text(973, y+45, f'{_number(mean(group), 5)} dB', 33, fg, weight=600)
        if i < 2:
            line(973, y+70, 1365, y+70)
    text(973, 587, ('Passes 7–10 remain open.' if len(rows)==11 else f'{15-len(rows)} passes remain open.') if partial else 'Each set was measured separately.', 19)
    line(46, 622, 1374, 622)

    text(46, 662, 'Level relative to 1 kHz (dB)' if partial else 'Mean level relative to 1 kHz (dB)', 24, fg, weight=600)
    freq_x = [left + (right-left)*(f-80)/80 for f in FREQUENCIES]
    plot(freq_x, spectra, 702, 902, 5)
    for x, f in zip(freq_x, FREQUENCIES):
        text(x, 934, f, 19, fg if f == 100 else soft, 'middle', 600 if f == 100 else 400)
    text((left+right)/2, 968, 'Frequency (Hz)', 19, soft, 'middle')

    line(920, 646, 920, 964)
    text(946, 662, 'Recorded levels (dB)' if partial else 'Five-pass means (dB)', 23, fg, weight=600)
    text(946, 707, 'Hz', 18, soft, weight=600)
    columns = (1116, 1241, 1368)
    for x, label, color in zip(columns, short, colors):
        text(x, 707, label, 18, color, 'end', 600)
    for j, f in enumerate(FREQUENCIES):
        y = 746+j*40
        if f == 100:
            put(f'<rect x="935" y="{y-26}" width="446" height="36" rx="5" fill="#1B3449"/>')
        text(946, y, f, 19, fg if f == 100 else soft, weight=600 if f == 100 else 400)
        for x, group, color in zip(columns, spectra, colors):
            text(x, y, _number(group[j], 5), 19, color, 'end')
    line(46, 989, 1374, 989)
    if restart:
        notice = f'CH2 pass 7 started {restart["gap_min"]:.1f} minutes after pass 6 shut down. Passes 6–10 include this interruption.'
        marker(56, 1015, 2)
        text(76, 1021, notice, 20, colors[2], weight=600)
    else:
        text(46, 1021, 'CH1 and CH2 passes 1–5 show five-pass means below. The last series includes only completed passes. No missing points were filled.' if partial else 'Each pass uses its own 1 kHz reference. The three sets align by pass order. Means use unrounded dB values.', 18)
    return ''.join(svg + ['</svg>']).encode('utf-8')


def publish(rows, dest, *, partial=False, restart=None):
    """Write inputs.png atomically and return the path to the finished comparison."""
    source = _draw(rows, partial=partial, restart=restart)
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest) as scratch:
        out = Path(scratch) / 'inputs.png'
        subprocess.run(['rsvg-convert', '--width', '2130', '-o', str(out)], input=source, check=True)
        return out.replace(dest / 'inputs.png')
