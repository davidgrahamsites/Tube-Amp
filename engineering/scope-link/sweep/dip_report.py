"""Build the FB-361 diagnostic page from the recorded range changes."""
import csv
from pathlib import Path
from statistics import mean
from dip_analysis import ratio

out = Path(__file__).resolve().parent.parent / 'evidence/2026-12-23-dip'
record = Path((out/'records.txt').read_text().splitlines()[0])
base = record.as_uri()
with (out/'fits.csv').open() as f:
    rows = list(csv.DictReader(f))

groups = {}
for r in rows:
    groups.setdefault((int(r['block']), int(r['Hz'])), []).append(r)
def rms(b,hz):
    return mean(float(r['RMS_codes']) for r in groups[b,hz])
def db(b,hz):
    return ratio(rms(b,hz),rms(b,1000))

colors=['#095e9f','#b24614','#563798','#0d746d']
def chart():
    x=lambda h:84+(h-80)*7.8
    y=lambda v:54-v*1030
    parts=['<svg role="img" aria-label="Relative level near 100 Hz for each scope setting" viewBox="0 0 760 312" xmlns="http://www.w3.org/2000/svg" fill="#19344b" font-size="15">']
    for t in [0,-.05,-.10,-.15,-.20]:
        parts.append(f'<path d="M84 {y(t)}H708" stroke="#b8cddb"/><text text-anchor="end" x="73" y="{y(t)+5}">{t:.2f}</text>')
    parts.append('<text x="16" y="23" font-weight="650">dB relative to 1 kHz</text>')
    for hz in (80,90,100,110,125,160):
        parts.append(f'<text text-anchor="middle" x="{x(hz)}" y="285">{hz}</text>')
    parts.append('<text text-anchor="end" x="749" y="285">Hz</text>')
    for b in (1,2,3,4):
        points=[(x(hz),y(db(b,hz))) for block,hz in sorted(groups) if b==block and hz!=1000]
        color=colors[b-1]
        if b==1:parts.append(f'<polyline stroke="{color}" fill="none" stroke-width="2" points="'+ ' '.join(f'{u},{v}' for u,v in points)+'"/>')
        for u,v in points:
            if b==1:parts.append(f'<circle cx="{u}" cy="{v}" r="7" stroke="{color}" stroke-width="2.5" fill="white"/>')
            elif b==2:parts.append(f'<rect x="{u-5}" y="{v-5}" width="10" height="10" fill="{color}"/>')
            elif b==3:parts.append(f'<path d="M{u-5} {v-5}l10 10m0 -10l-10 10" stroke="{color}" stroke-width="2.5"/>')
            else:parts.append(f'<circle cx="{u}" cy="{v}" r="3.4" fill="{color}"/>')
    return ''.join(parts)+'</svg>'

table=''
for b in range(1,5):
    r=groups[b,100][0]
    image=r['trace'].rsplit('-',1)[0]+'.png'
    table+=f"""<tr><th style="color:{colors[b-1]}">{['○ A','■ B','× A again','● C'][b-1]}</th>
<td>{r['mV_per_div']}</td><td>{r['ms_per_div']}</td><td>{rms(b,100):.4f}</td><td>{rms(b,1000):.4f}</td>
<td><a href="{base}/readings/{image}">{db(b,100):.4f}</a></td></tr>"""

page=r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Scope Link · 100 Hz dip</title>
<link rel="stylesheet" href="../../../../docs/engineering-reader/assets/katex/katex.min.css">
<script defer src="../../../../docs/engineering-reader/assets/katex/katex.min.js"></script>
<script defer src="../../../../docs/engineering-reader/assets/katex/auto-render.min.js"></script>
<script defer src="../../../../docs/engineering-reader/assets/math.js"></script>
<style>body{background:#f1f6fa;color:#152f43;font:17px/1.54 system-ui,sans-serif;margin:0}main{background:#fff;max-width:820px;margin:auto;padding:clamp(1rem,4vw,3rem)}h1,h2{line-height:1.1}h1{font-size:clamp(1.8rem,4vw,2.6rem)}h2{margin-top:2rem}a{color:#045d90}aside{padding:.8rem 1rem;background:#e8f5fa;border-left:4px solid #167a9f}table{width:100%;font-size:.92rem;border-collapse:collapse;text-align:right;font-variant-numeric:tabular-nums}th,td{padding:.55rem;border-bottom:1px solid #cfdde5}th:first-child{text-align:left;white-space:nowrap}div{overflow:auto}svg{display:block;width:100%;min-width:490px}li{margin-bottom:.5rem}small{color:#395871}.katex{font-size:1.05em}p{overflow-wrap:anywhere}</style></head>
<body><main><small>BENCH RECORD &nbsp; / &nbsp; 23 DEC 2026 &nbsp; / &nbsp; FB-361</small>
<h1>Why does the level fall near 100 Hz?</h1>
<aside><strong>The Siglent range affects the reading.</strong> Moving from 50 to 100 mV/div made the dip about 0.03 dB deeper. The value returned close to its starting point at 50 mV/div. The shared dip remains unexplained.</aside>
<p>The Rigol DG1022 drove the Siglent SDS1062CM through the original CH1 BNC connection. The setting stayed at 200 mVpp sine, High Z and zero offset. The Siglent used DC coupling and 1×. The Instek and amplifier were outside the test.</p>
<div>CHART</div>
<p>The blue line joins the readings at the first setting. Other markers show measured points only. Each group uses its own 1 kHz reference. At 50 mV/div and 5 ms/div, the readings at 100 and 110 Hz were nearly equal. This is a broad change in level.</p>
<div><table><thead><tr><th>Group</th><th>mV/div</th><th>ms/div</th><th>100 Hz<br>RMS codes</th><th>1 kHz<br>RMS codes</th><th>100 Hz<br>dB</th></tr></thead><tbody>TABLE</tbody></table></div>
<p>Open a dB value to see the corresponding Siglent screen. The calculation uses the raw trace. Each screen follows its traces. The peak values on the screen use a different method.</p>
<h2>How the levels were checked</h2>
<p>Measure three 15,000-sample traces per step. Keep each rejected trace separate. The period check rejected 19 traces before 69 passed at 23 steps. Both Rigol outputs read OFF after the check. The scope returned to 50 mV/div and 25 ms/div.</p>
<p>Fit a constant, sine and cosine at the test frequency. The model assumes the 15,000 samples span 12 horizontal divisions. The measured period had to agree within 1.5%. The residual had to stay below 8% of the fitted RMS amplitude. Use the same voltage range for both terms of each ratio.</p>
<div>\(x_i=c+a\cos(\omega i)+b\sin(\omega i),\quad A_{\rm RMS}=\sqrt{(a^2+b^2)/2}\)</div>
<p>Average the fitted level at each frequency. For group A the result is</p>
<div>\(20\log_{10}(34.782543/35.333475)=-0.1365\ {\rm dB}\)</div>
<p>This equals about 1.56% less voltage. Rechecking the four previous sweeps by sine fitting gave a mean of −0.140 dB. Rounding of the displayed peaks can affect their spread. The fitted traces also show the dip.</p>
<h2>Could the connector be oxidized?</h2>
<p>A corroded contact can cause an intermittent connection. Simple added resistance would reduce the level across this band. It would not explain why the level rises again on either side of 100 Hz.</p>
<p>For scale, assume a purely resistive 1 MΩ scope input and a 50 Ω source. Ignore cable and input capacitance for this estimate. The extra series resistance needed to cause 0.14 dB loss relative to a clean connection is about 16.25 kΩ.</p>
<div>\(R=(1{,}000{,}000+50)(10^{0.14/20}-1)\ \Omega\approx16{,}250\ \Omega\)</div>
<p>This is an illustration. No resistance measurement or connector inspection was made. A damaged shield, intermittent contact or nonlinear film needs a separate check.</p>
<h2>Separate the parts</h2>
<ol><li>Confirm both outputs OFF before changing a cable. Keep the settings and ports fixed. Try another BNC cable. Then repeat with the original cable. A change can also come from reseating a contact.</li>
<li>Change only the Rigol end to CH2. Keep Siglent CH1 fixed. Use the same verified sine settings on the selected output. Return to CH1 to see if the effect repeats.</li>
<li>Return the Rigol to CH1. Change only the Siglent end to CH2. Match coupling, range, probe factor, timebase and trigger source. Compare with CH1 again.</li>
<li>If both channels behave alike, use an independent meter with adequate AC bandwidth, resolution and known relative accuracy at 100 Hz and 1 kHz. A second known source can also check the scope. Shared channel circuitry can hide a common error.</li></ol>
<p>No instrument calibration, amplifier diagnosis or T05 result follows from this test.</p>
<h2>Evidence and terms</h2>
<p><a href="fits.csv">69 fits</a> · <a href="prior-fit.csv">Prior traces</a> · <a href="BASE/readings.log">USB log</a> · <a href="BASE/readings/after.json">Outputs</a> · <a href="BASE/readings/off.png">Final screen</a> · <a href="../2026-12-23-repeats/index.html">Four sweeps</a> · <a href="../../sweep/dip_analysis.py">Analysis</a> · <a href="../../sweep/DipCheck.swift">Acquisition</a></p>
<p><a href="https://siglent.fi/data/SDS/SDS1000_UserManual_EN.pdf#page=138">Siglent input</a> · <a href="https://innovationzone.fyp.uconn.edu/wp-content/uploads/sites/1934/2016/10/DG1022_UserGuide_EN-waveform_generator.pdf#page=139">Rigol output</a> · <a href="https://www.mdpi.com/2227-7080/10/6/124">Contact degradation</a></p>
<p><strong>Vocabulary.</strong> BNC is the coaxial connector. CH1 is channel one. Hz means cycles per second. kHz means 1,000 Hz. mVpp is the peak-to-peak voltage in millivolts. High Z selects a high-impedance load. DC coupling retains the constant part of the signal. RMS means root mean square. Codes are digitizer counts. The fit uses sample index i, offset c, coefficients a and b and angular frequency ω in radians per sample. A decibel (dB) gives a level ratio. A division (div) is one screen grid interval. Ω means ohms.</p>
</main></body></html>'''
(out/'index.html').write_text(page.replace('BASE/',base+'/').replace('CHART',chart()).replace('TABLE',table))

