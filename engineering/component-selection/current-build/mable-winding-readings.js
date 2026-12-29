/* Record three sequential handheld-meter readings from a loose transformer. */
(() => {
  const byId = name => document.getElementById('mable-' + name);
  const form = byId('reading-form');
  const result = byId('result');
  const status = byId('save-status');
  const copy = byId('copy');
  const download = byId('download');
  const emptyText = result.textContent;
  let record = '';

  const val = name => byId(name).value.trim();
  function band(name) {
    const x = byId(name).valueAsNumber;
    const u = byId(name + '-limit').valueAsNumber;
    if (!(u > 0 && x > u && Number.isFinite(x + u))) return null;
    return {x, u, lo: x - u, hi: x + u, text: val(name) + ' ± ' + val(name + '-limit')};
  }

  function select() {
    const p = band('p1'), q = band('p2'), r = band('load-ohm');
    if (!p || !q) return 'Enter both winding readings and positive error limits.';
    const gap = 8 * Number.EPSILON * Math.max(p.hi, q.hi);
    const end = p.hi + gap < q.lo ? 'P1' : q.hi + gap < p.lo ? 'P2' : '';
    if (!end) return 'Stop. The ranges touch or overlap. Recheck the contacts.';
    if (!byId('tap').checked) return 'Check the center tap and loose parts first.';
    if (val('end') !== end) return 'Use ' + end + ' as the lower resistance end. Check the selected terminal.';
    if (!r || !val('load')) return 'Enter the fitted load and its absolute error limit.';
    const [low, high] = byId('load').selectedIndex === 1 ? [49.8501, 49.9499] : [49.5, 50.5];
    if (r.lo < low - 1e-13 || r.hi > high + 1e-13) return 'Recheck the load. Keep the full range inside ' + low + '–' + high + ' kΩ.';
    return '';
  }

  function evaluate(problem) {
    if (problem || !form.checkValidity() || !val('unit') || !val('meter') || !val('cap')) return '';
    const a = band('before'), b = band('after'), y = band('high');
    if (!a || !b || !y) return '';
    const drift = b.x - a.x;
    const limits = [1000 * y.lo / Math.max(a.hi,b.hi), 1000 * y.hi / Math.min(a.lo,b.lo)];
    const first = 1000 * y.x / a.x, last = 1000 * y.x / b.x, percent = 100 * drift / a.x;
    if (![first, last, percent, ...limits].every(Number.isFinite) || !(limits[0] > 0)) return '';
    const reason = Math.abs(drift) > a.u + b.u + 1e-10 ? 'The input change exceeds both error limits combined.'
      : [a,b].some(v => Math.abs(v.x - 100) > v.u + 1e-10) ? 'Both input ranges must include 100 mV RMS.' : '';
    const fmt = x => Number(x.toPrecision(6));
    return [
      'MATR0206 · 1 kHz · loose transformer · ' + new Date().toISOString(),
      'Sample  ' + val('unit') + '    Room  ' + (val('room') || '—') + ' °C',
      'B–P1  ' + band('p1').text + ' Ω    B–P2  ' + band('p2').text + ' Ω',
      'Selected ' + val('end') + ' to B    ' + val('load'),
      'Load  ' + band('load-ohm').text + ' kΩ    Capacitor  ' + val('cap'),
      'Meter, ranges and source  ' + val('meter'),
      'Tap, isolation, parts, clean sine and unchanged setup confirmed.',
      '8–0 before  ' + a.text + ' mV RMS',
      val('end') + '–B loaded  ' + y.text + ' V RMS',
      '8–0 after  ' + b.text + ' mV RMS',
      'Gain before  ' + fmt(first) + ' V/V    Gain after  ' + fmt(last) + ' V/V',
      'Input drift  ' + fmt(drift) + ' mV RMS    ' + fmt(percent) + '%',
      reason ? 'HOLD · Raw ratios only. Repeat the test. ' + reason : 'Gain range with reading errors  ' + limits.map(fmt).join('–') + ' V/V.',
      'Check loading separately. Sequential readings cannot establish phase. No hardware sign-off.'
    ].join('\n');
  }

  function update(event) {
    const input = event?.target;
    if (input?.id !== 'mable-steady' && input?.form === form) byId('steady').checked = false;
    const problem = select();
    byId('decision').textContent = problem || 'Winding and load ranges checked. Verify polarity separately.';
    record = evaluate(problem);
    result.textContent = record || emptyText;
    copy.disabled = download.disabled = !record;
    status.textContent = '';
  }

  form.addEventListener('submit', event => event.preventDefault());
  form.addEventListener('input', update);
  form.addEventListener('change', update);
  window.addEventListener('pageshow', update);

  copy.addEventListener('click', async () => {
    if (!record) return;
    try {
      await navigator.clipboard.writeText(record);
      status.textContent = 'Record copied.';
    } catch {
      const selection = window.getSelection();
      const range = document.createRange();
      range.selectNodeContents(result);
      selection.removeAllRanges();
      selection.addRange(range);
      status.textContent = 'Record selected. Use your device’s Copy command or save the text file.';
    }
  });

  download.addEventListener('click', () => {
    if (!record) return;
    const url = URL.createObjectURL(new Blob([record + '\n'], {type: 'text/plain;charset=utf-8'}));
    const link = document.createElement('a');
    link.href = url;
    const name = byId('unit').value.trim().replace(/[^\p{L}\p{N}._-]+/gu, '-');
    link.download = 'MATR0206-' + name + '-1kHz.txt';
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  update();
})();
