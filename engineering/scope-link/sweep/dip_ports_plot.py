"""Plot two separately recorded sets of five Rigol output measurements."""
import math
from pathlib import Path
from statistics import mean
import subprocess
import tempfile
from xml.sax.saxutils import escape

if __package__:
    from .dip_trend_plot import _number, _ticks
else:
    from dip_trend_plot import _number, _ticks


FREQUENCIES = (80, 90, 100, 110, 125, 160)


def _series(rows):
    order = [(2, n) for n in range(11, 16)] + [(1, n) for n in range(1, 6)]
    if [(r['channel'], r['run']) for r in rows] != order:
        raise ValueError('Expected CH2 passes 11–15 followed by CH1 passes 1–5')
    for row in rows:
        response = row['response']
        if set(response) != set(FREQUENCIES):
            raise ValueError('Each pass needs the six frequencies from 80 to 160 Hz')
        if not all(math.isfinite(v) for v in [row['level_dB'], *response.values()]):
            raise ValueError('All levels must be finite')
        if not math.isclose(row['level_dB'], response[100], abs_tol=1e-6):
            raise ValueError('The 100 Hz level must agree with the first group response')
    sets = [rows[:5], rows[5:]]
    levels = [[r['level_dB'] for r in group] for group in sets]
    # Each pass has already been normalized to its own 1 kHz reference.
    spectra = [[mean(r['response'][hz] for r in group) for hz in FREQUENCIES]
               for group in sets]
    return levels, spectra


def _draw(rows):
    levels, spectra = _series(rows)
    avg2, avg1 = map(mean, levels)
    bg, fg, soft, grid = '#0B1929', '#F4F8FF', '#B8CBDF', '#2A4258'
    ch2, ch1 = '#D4B1FF', '#50DFDA'
    left, right = 208, 813
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1320" height="1000" viewBox="0 0 1320 1000">',
           f'<rect width="1320" height="1000" fill="{bg}"/>']
    put = svg.append

    def text(x, y, label, size=19, color=soft, anchor='start', weight=400):
        put(f'<text x="{x}" y="{y}" font-family="Helvetica Neue,Arial,sans-serif" '
            f'font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">'
            f'{escape(str(label))}</text>')

    def line(x1, y1, x2, y2, color=grid, width=1, dash='none'):
        put(f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{color}" '
            f'stroke-width="{width}" stroke-dasharray="{dash}"/>')

    def marker(x, y, group):
        # The inner diamond stays visible when both readings coincide.
        if group == 0:
            put(f'<circle cx="{x}" cy="{y}" r="9" stroke="{ch2}" stroke-width="3" fill="{bg}"/>')
        else:
            put(f'<path d="M{x} {y-7}l7 7 -7 7 -7 -7Z" fill="{ch1}" stroke="{bg}" stroke-width="1"/>')

    def signed(value, digits):
        return ('+' if round(value, digits) > 0 else '') + _number(value, digits)

    def plot(xs, data, top, bottom, divisions):
        ticks = _ticks(data[0] + data[1], divisions)
        step = ticks[1] - ticks[0]
        digits = next(d for d in range(10) if math.isclose(step, round(step, d)))

        def y(v):
            return top + (bottom - top) * (ticks[-1] - v) / (ticks[-1] - ticks[0])

        for v in ticks:
            line(left, y(v), right, y(v), '#65819B' if v == 0 else grid)
            text(left - 24, y(v) + 6, _number(v, digits), 18, soft, 'end')
        for x in xs:
            line(x, top, x, bottom)
        for values, color, dash in zip(data, (ch2, ch1), ('none', '9 6')):
            coords = ' '.join(f'{x},{y(v)}' for x, v in zip(xs, values))
            put(f'<polyline points="{coords}" stroke="{color}" stroke-width="3" '
                f'fill="none" stroke-dasharray="{dash}"/>')
        for group, values in enumerate(data):
            for x, v in zip(xs, values):
                marker(x, y(v), group)

    text(45, 55, 'Rigol output comparison', 38, fg, weight=700)
    text(1274, 53, 'DG1022   →   Siglent SDS1062CM CH1', 24, fg, 'end', 600)
    text(47, 92, '200 mVpp sine     ·     50 mV/div     ·     5 ms/div     ·     First group of each pass     ·     Separate sets, CH2 measured first', 20)
    line(46, 114, 1274, 114)
    text(46, 155, '100 Hz relative to 1 kHz (dB)', 25, fg, weight=600)
    for i, (x, color, label) in enumerate([(668, ch2, 'CH2   ·   passes 11–15'), (990, ch1, 'CH1   ·   passes 1–5')]):
        line(x, 148, x+58, 148, color, 3, 'none' if i == 0 else '9 6')
        marker(x+29, 148, i)
        text(x+72, 155, label, 19, color, weight=600)

    order_x = [left + (right-left)*j/4 for j in range(5)]
    plot(order_x, levels, 191, 443, 6)
    text(46, 479, 'Order in set', 18)
    text(46, 518, 'CH2 (dB)', 19, ch2, weight=600)
    text(46, 554, 'CH1 (dB)', 19, ch1, weight=600)
    for j, x in enumerate(order_x):
        text(x, 479, j+1, 19, soft, 'middle', 600)
        text(x, 518, _number(levels[0][j], 5), 20, ch2, 'middle', 600)
        text(x, 554, _number(levels[1][j], 5), 20, ch1, 'middle', 600)

    line(890, 195, 890, 558)
    text(948, 220, 'Mean at 100 Hz', 22, fg, weight=600)
    for i, (color, label, value) in enumerate([(ch2, 'CH2', avg2), (ch1, 'CH1', avg1)]):
        y = 283 + 66*i
        text(948, y, label, 22, color, weight=600)
        text(1260, y, f'{_number(value, 5)} dB', 28, color, 'end', 600)
    line(948, 387, 1260, 387)
    text(948, 435, 'CH1 mean minus CH2 mean', 20)
    text(948, 494, f'{signed(avg1-avg2, 5)} dB', 36, fg, weight=700)
    text(948, 536, 'Five passes per output', 18)
    line(46, 583, 1274, 583)

    text(46, 623, 'Mean level relative to 1 kHz (dB)', 24, fg, weight=600)
    freq_x = [left + (right-left)*(f-80)/80 for f in FREQUENCIES]
    plot(freq_x, spectra, 657, 866, 5)
    for x, f in zip(freq_x, FREQUENCIES):
        text(x, 900, f, 19, fg if f == 100 else soft, 'middle', 600 if f == 100 else 400)
    text((left+right)/2, 932, 'Frequency (Hz)', 19, soft, 'middle')
    line(890, 611, 890, 926)
    text(920, 624, 'Five-pass means (dB)', 22, fg, weight=600)
    text(922, 668, 'Hz', 18, soft, weight=600)
    text(1113, 668, 'CH2', 18, ch2, 'end', 600)
    text(1260, 668, 'CH1', 18, ch1, 'end', 600)
    for j, f in enumerate(FREQUENCIES):
        y = 707+j*40
        if f == 100:
            put(f'<rect x="909" y="{y-26}" width="367" height="36" rx="5" fill="#1B3449"/>')
        text(922, y, f, 19, fg if f == 100 else soft, weight=600 if f == 100 else 400)
        text(1113, y, _number(spectra[0][j], 5), 19, ch2, 'end')
        text(1260, y, _number(spectra[1][j], 5), 19, ch1, 'end')

    line(46, 950, 1274, 950)
    text(46, 982, 'Each pass uses its own 1 kHz reference. The two sets are aligned by pass order. Means use unrounded dB values.', 18)
    return ''.join(svg + ['</svg>']).encode('utf-8')


def publish(rows, dest):
    """Write ports.png atomically. Return the path to the finished comparison."""
    source = _draw(rows)
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest) as scratch:
        out = Path(scratch) / 'ports.png'
        subprocess.run(['rsvg-convert', '--width', '1980', '-o', str(out)], input=source, check=True)
        return out.replace(dest / 'ports.png')
