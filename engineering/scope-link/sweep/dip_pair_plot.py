"""Offline plot for the four five-pass sets recorded on Siglent CH2."""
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


def _series(rows):
    # The caller supplies chronological records, ten for each Rigol output.
    if len(rows) != 20:
        raise ValueError('Expected 10 passes from Rigol CH1 followed by 10 from CH2')
    values = []
    for n, row in enumerate(rows, 1):
        level = float(row['level_dB'])
        response = [level if f == 100 else float(row[f'level_{f}Hz_dB']) for f in FREQUENCIES]
        if not all(map(math.isfinite, response)):
            raise ValueError(f'Nonfinite response in row {n}')
        if 'level_100Hz_dB' in row and not math.isclose(
                level, float(row['level_100Hz_dB']), abs_tol=1e-6):
            raise ValueError(f'100 Hz levels disagree in row {n}')
        values.append(response)
    groups = [values[i:i+5] for i in range(0, 20, 5)]
    levels = [[r[FREQUENCIES.index(100)] for r in group] for group in groups]
    spectra = [[mean(column) for column in zip(*group)] for group in groups]
    return levels, spectra


def _draw(rows):
    levels, spectra = _series(rows)
    bg, fg, soft, grid = '#0B1929', '#F4F8FF', '#B8CBDF', '#2A4258'
    colors = ('#50DFDA', '#91B4FF', '#D4B1FF', '#FFAC73')
    dashes = ('none', '12 6', '7 5', '3 5')
    starts = (1, 6, 1, 6)
    names = [f'CH{1+i//2}   {n}–{n+4}' for i, n in enumerate(starts)]
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1120" viewBox="0 0 1600 1120">',
           f'<rect width="1600" height="1120" fill="{bg}"/>']
    put = svg.append

    def text(x, y, label, size=20, color=soft, anchor='start', weight=400):
        put(f'<text x="{x}" y="{y}" font-family="Helvetica Neue,Arial,sans-serif" '
            f'font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">'
            f'{escape(str(label))}</text>')

    def line(x1, y1, x2, y2, color=grid, width=1, dash='none'):
        put(f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{color}" '
            f'stroke-width="{width}" stroke-dasharray="{dash}"/>')

    def marker(x, y, group, nested=False):
        # Use nested markers so near-coincident frequency means remain visible.
        color = colors[group]
        if not nested:
            # Balance marker sizes on the timeline where no points overlap.
            scale = (0.64, 0.89, 1.32, 1.67)[group]
            put(f'<g transform="translate({x} {y}) scale({scale})">')
            x = y = 0
        if group == 0:
            put(f'<circle cx="{x}" cy="{y}" r="13" fill="{bg}" stroke="{color}" stroke-width="3"/>')
        elif group == 1:
            put(f'<rect x="{x-8}" y="{y-8}" width="16" height="16" rx="2" fill="{bg}" '
                f'stroke="{color}" stroke-width="2.5"/>')
        elif group == 2:
            put(f'<path d="M{x} {y-7}l7 7 -7 7 -7 -7Z" fill="{color}" stroke="{bg}" stroke-width="1"/>')
        else:
            put(f'<circle cx="{x}" cy="{y}" r="4.5" fill="{color}" stroke="{bg}" stroke-width="1.5"/>')

        if not nested:
            put('</g>')

    def axis(data, left, right, top, bottom, divisions):
        ticks = _ticks([v for group in data for v in group], divisions)
        step = ticks[1]-ticks[0]
        digits = next(d for d in range(10) if math.isclose(step, round(step, d)))

        def y(v):
            return top + (bottom-top)*(ticks[-1]-v)/(ticks[-1]-ticks[0])

        for v in ticks:
            line(left, y(v), right, y(v), '#65819B' if v == 0 else grid)
            text(left-24, y(v)+6, _number(v, digits), 19, soft, 'end')
        return y

    text(45, 57, 'Rigol outputs on Siglent CH2', 40, fg, weight=700)
    text(1554, 54, 'Rigol DG1022   →   Siglent SDS1062CM', 25, fg, 'end', 600)
    text(47, 97, 'Fixed input     ·     Siglent CH2     ·     DC coupling     ·     1×     ·     200 mVpp sine     ·     50 mV/div     ·     5 ms/div     ·     First group of each pass', 21)
    line(46, 120, 1554, 120)
    text(46, 164, '100 Hz relative to 1 kHz (dB)', 27, fg, weight=600)
    text(1554, 163, 'Separate recordings in pass order. Spacing does not show elapsed time.', 20, soft, 'end')
    starts_x = (145, 505, 895, 1255)
    xsets = [[x+69*j for j in range(5)] for x in starts_x]
    y = axis(levels, 124, 1558, 294, 528, 6)
    for i, (xs, group) in enumerate(zip(xsets, levels)):
        color = colors[i]
        x0 = xs[2]
        line(x0-158, 211, x0-111, 211, color, 3, dashes[i])
        marker(x0-135, 211, i)
        label = f'Rigol CH{1+i//2}   ·   Passes {starts[i]}–{starts[i]+4}'
        text(x0-99, 218, label, 21, color, weight=600)
        text(x0, 258, f'Mean  {_number(mean(group), 5)} dB', 24, fg, 'middle', 600)
        for x in xs:
            line(x, 294, x, 528)
        if i < 3:
            mid = (xs[-1]+xsets[i+1][0])/2
            line(mid, 191, mid, 610, '#45647D' if i==1 else grid, 2 if i==1 else 1)
        for j in range(1, 5):
            if i == 1 and j == 1:
                continue  # Actual interruption between Rigol CH1 passes 6 and 7.
            line(xs[j-1], y(group[j-1]), xs[j], y(group[j]), color, 3, dashes[i])
        for j, (x, level) in enumerate(zip(xs, group)):
            marker(x, y(level), i)
            text(x, 565, starts[i]+j, 19, color, 'middle', 600)
            text(x, 600, _number(level, 4), 17, fg, 'middle', 500)

    text(46, 565, 'Pass', 19)
    text(46, 600, 'dB', 19)
    pause_x = (xsets[1][0]+xsets[1][1])/2
    for dx in (-5, 5):
        line(pause_x+dx-3, 536, pause_x+dx+3, 520, colors[1], 3)
    for dx in (-5, 5):
        line(60+dx-3, 651, 60+dx+3, 635, colors[1], 3)
    text(84, 650, 'Rigol CH1 had an 18.3-minute interruption between passes 6 and 7. Both passes are included in the second mean.', 20, colors[1], weight=600)
    line(46, 677, 1554, 677)

    text(46, 719, 'Mean level relative to 1 kHz (dB)', 26, fg, weight=600)
    fx = [154 + (f-80)*8.5 for f in FREQUENCIES]
    fy = axis(spectra, fx[0], fx[-1], 759, 980, 5)
    for x, f in zip(fx, FREQUENCIES):
        line(x, 759, x, 980)
        text(x, 1017, f, 20, fg if f == 100 else soft, 'middle', 600 if f == 100 else 400)
    for i, values in enumerate(spectra):
        coords = ' '.join(f'{x},{fy(v)}' for x, v in zip(fx, values))
        put(f'<polyline points="{coords}" stroke="{colors[i]}" stroke-width="3" '
            f'fill="none" stroke-dasharray="{dashes[i]}"/>')
    for i, values in enumerate(spectra):
        for x, value in zip(fx, values):
            marker(x, fy(value), i, nested=True)
    text((fx[0]+fx[-1])/2, 1052, 'Frequency (Hz)', 20, soft, 'middle')

    line(888, 704, 888, 1049)
    text(929, 719, 'Five-pass means by Rigol output (dB)', 24, fg, weight=600)
    text(930, 766, 'Hz', 19, soft, weight=600)
    columns = (1110, 1254, 1398, 1542)
    for x, label, color in zip(columns, names, colors):
        text(x, 766, label, 19, color, 'end', 600)
    for j, f in enumerate(FREQUENCIES):
        row_y = 810+j*43
        if f == 100:
            put(f'<rect x="915" y="{row_y-28}" width="644" height="39" rx="5" fill="#1B3449"/>')
        text(930, row_y, f, 20, fg if f == 100 else soft, weight=600 if f == 100 else 400)
        for x, values, color in zip(columns, spectra, colors):
            text(x, row_y, _number(values[j], 5), 20, color, 'end')
    line(46, 1069, 1554, 1069)
    text(46, 1103, 'Each pass uses its own 1 kHz reference. Each mean uses five unrounded dB values. The Siglent input stayed on CH2.', 19)
    return ''.join(svg + ['</svg>']).encode('utf-8')


def plot(rows, path):
    """Write the four-set PNG to the given file path and return that path."""
    source = _draw(rows)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as scratch:
        out = Path(scratch) / 'pair.png'
        subprocess.run(['rsvg-convert', '--width', '2400', '-o', str(out)], input=source, check=True)
        return out.replace(path)
