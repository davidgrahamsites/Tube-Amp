"""Render a report only from the saved 1 kHz results."""
from pathlib import Path
import json
from plots import last,distortion,crests

HERE=Path(__file__).resolve().parent
E=HERE/'evidence'
ASSETS='../../../../docs/engineering-reader/assets'
NAMES={'THD_pct':'THD','compression_dB':'Gain loss','widest_crest_pct':'Flat crest','grid_max_V':'EL34 grid'}
UNITS={'THD_pct':'%','compression_dB':' dB','widest_crest_pct':'%','grid_max_V':' V'}

def marker_rows(q):
    html=[]
    for r in q['markers']:
        a,b=r['input_mVpk']
        l,h=r['power_W']
        direction='Rising' if r['direction_by_window'][-1]==1 else 'Falling'
        key=r['key']
        status='Agree' if r['agreement'] else 'Disagree'
        if not r['within_span']:
            status+=' · hold'
        html.append(f'<tr><td>{r["channel"].title()}</td><td>{NAMES[key]} {r["threshold"]:g}{UNITS[key]}</td><td>{direction}</td><td>{a:g}–{b:g}</td><td>{l:.4f}–{h:.4f}</td><td>{status}</td></tr>')
    return '\n'.join(html)

def harmonic_rows(q,ch):
    html=[]
    for row in q['sweep']:
        if row['channel']!=ch:continue
        win=last(row)
        cells=''.join(f'<td>{v*1000:.3f}</td>' for v in win['H1_to_H10_Vrms'][1:])
        span='Pass' if row['within_span'] else 'Hold'
        html.append(f'<tr><th scope="row">{row["input_mVpk"]:g}</th><td>{win["fundamental_W"]:.4f}</td><td>{win["THD_pct"]:.4f}</td><td>{span}</td>{cells}</tr>')
    heads=''.join(f'<th>H{i}</th>' for i in range(2,11))
    return f'<details><summary>{ch.title()} · {len(html)} input levels</summary><table class="terms"><caption>Input in mV peak. H2–H10 in mV RMS. The span check covers both steps and windows.</caption><thead><tr><th>Input</th><th>W</th><th>THD %</th><th>Span</th>{heads}</tr></thead><tbody>'+''.join(html)+'</tbody></table></details>'

def render(q):
    markers=marker_rows(q)
    ref=q['full_model_same_final_window']
    rated=last(q['long_controls'][0])
    def find(ch,mv):
        return last(next(w for w in q['sweep'] if w['channel']==ch and w['input_mVpk']==mv))
    clean=find('clean',2.)
    mv=(q['paired_match_levels_mVpk'] or [.13])[-1]
    drive=find('drive',mv)
    gap=1000*abs(clean['fundamental_W']-drive['fundamental_W'])
    label='within' if gap<=1 else 'outside'
    anchors=''
    for r in q['long_controls']:
        s=last(r)
        a=find(r['channel'],r['input_mVpk'])
        anchors+=f'<tr><td>{r["channel"].title()} · {r["input_mVpk"]:g} mV</td><td>{a["fundamental_W"]:.5f}</td><td>{s["fundamental_W"]:.5f}</td><td>{a["THD_pct"]:.5f}</td><td>{s["THD_pct"]:.5f}</td><td>{r["power_span_W"]*1000:.3f} mW / {r["THD_span_points"]:.5f} points</td></tr>'
    v=rated['H1_to_H10_Vrms']
    rss=sum(a*a for a in v[1:])**.5
    s=q['source_max_THD_pct']
    rails=q['constants_V']
    return rf'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Clean and Drive distortion at 1 kHz · Renegade</title>
<!-- reader-head --><meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="{ASSETS}/reader.css"><link rel="stylesheet" href="{ASSETS}/katex/katex.min.css">
<script defer src="{ASSETS}/katex/katex.min.js"></script><script defer src="{ASSETS}/katex/auto-render.min.js"></script>
<script defer src="{ASSETS}/math.js"></script><!-- /reader-head -->
<style>
header{{border-color:#e58858;background:#122b46}}header a{{color:#f0f5ff}}h2,strong,a{{color:#194979}}figure{{margin:24px 0}}img{{width:100%;display:block}}figcaption,caption{{font-size:.9em;text-align:left;color:#43556a;padding:8px 0}}td,th{{font-variant-numeric:tabular-nums}}.terms{{font-size:14px}}.terms td,.terms th{{white-space:nowrap;padding:7px}}.terms th[scope=row]{{position:sticky;left:0}}summary{{color:#194979}}code{{background:#eff3f6}}
</style></head><body><!-- reader-nav --><header><nav aria-label="Document navigation"><a href="../../../../docs/engineering-reader/index.html">Engineering status</a><a href="#crossings">Crossings</a><a href="#terms">Harmonics</a><a href="#model">Model limits</a><a href="#key">Vocabulary</a></nav></header><!-- /reader-nav -->
<main><p class="eyebrow">Electric Renegade · Revision B · FB-460 · December 26, 2026</p>
<h1>When does the output flatten?</h1>
<p>A quiet note can have more distortion than a louder note. The 1 kHz test below follows the changes as the pickup level rises. It compares Clean and Drive into an 8 Ω resistor with feedback from the fixed 4 Ω tap.</p>
<p class="notice"><strong>Keep 25 W as a target.</strong> The reduced circuit uses fixed supply voltages and a linear effects return. At the Clean reference input it differs from the protected model by {ref["reduced_minus_full_W"]:+.3f} W and {ref["reduced_minus_full_points"]:+.3f} percentage points. Keep the existing bias and feedback values for review. This comparison cannot rate a speaker, prove a circuit change or authorize power.</p>
<figure><a href="evidence/distortion.svg"><img src="evidence/distortion.svg" alt="Clean and Drive voltage distortion as power rises. The dashed horizontal lines mark one and five percent."></a>
<figcaption>1 kHz · 8 Ω · 198 V, 50 Hz supply model used to set the fixed rails. Both scales are logarithmic. Each symbol shows the final 10 ms at the finer step. Lines connect sampled levels. Open the figure to enlarge it.</figcaption></figure>
<p><strong>Compare the channels near 1 W.</strong> Clean at 2 mV peak gave {clean["fundamental_W"]:.6f} W and {clean["THD_pct"]:.4f}% THD. Drive at {mv:g} mV peak gave {drive["fundamental_W"]:.6f} W and {drive["THD_pct"]:.4f}% THD. The {gap:.3f} mW difference falls {label} the 1 mW matching target for these two final windows. The pickup amplitudes differ.</p>
<section id="crossings"><h2>Find each observed crossing</h2>
<p>Read the two adjacent drive levels in each row. Use the final 10 ms at the finer step for the listed powers. All four readings must cross in the same direction to agree. A hold means the spread at one or both levels exceeded the numerical screen. Additional crossings can occur between samples.</p>
<table><thead><tr><th>Channel</th><th>Marker</th><th>Direction</th><th>Pickup mV peak</th><th>Power W</th><th>Four readings</th></tr></thead><tbody>{markers}</tbody></table>
<figure><a href="evidence/crests.svg"><img src="evidence/crests.svg" alt="One average output cycle at three input levels on each channel. Each trace is scaled to its own peak."></a><figcaption>Each trace shows ten cycles averaged by phase. Each label gives pickup peak voltage. Check the top and bottom of the wave separately. See <a href="evidence/cycles.csv">the average cycles in volts</a>.</figcaption></figure>
<p>Use the first 1 dB gain loss as a compression marker. Compare with 2 mV peak on Clean and 0.13 mV peak on Drive. The grid marker is the point where either modeled EL34 first reaches −1 V relative to its cathode. The tube model starts grid current above that value. This is an approximate model of the tube.</p>
<p>For this comparison, mark visible flattening when either peak stays within 2% of its maximum magnitude for at least 12% of one cycle. A pure sine gives \(100\cos^{{-1}}(0.98)/\pi=6.38\%\). This chosen rule identifies a broad crest. Soft clipping has no single exact onset. Neither compression nor grid current alone proves clipping.</p></section>
<section id="terms"><h2>Read the harmonics</h2>
<p>Use the finer step and last 10 ms in the tables. The <a href="evidence/harmonics.csv">full table</a> includes both windows, both steps, the harmonic phases and the two longer controls. The <a href="evidence/results.json">calculation record</a> includes the interpolation controls and individual crossing directions.</p>
{harmonic_rows(q,'clean')}{harmonic_rows(q,'drive')}
<h3>Check one level by hand</h3>
<p>Use the last 100 ms of the longer Clean test at 11.026 mV peak. The load is 8 Ω. The first harmonic is \(V_1\) in volts RMS. Combine the other nine RMS voltages as \(V_H\).</p>
\[P_1=\frac{{V_1^2}}{{R}}=\frac{{{v[0]:.6f}^2}}{{8}}={rated["fundamental_W"]:.5f}\ \mathrm{{W}}\]
\[V_H=\sqrt{{\sum_{{k=2}}^{{10}}V_k^2}}={rss:.6f}\ \mathrm{{V}}\]
\[\mathrm{{THD}}=100\frac{{V_H}}{{V_1}}=100\frac{{{rss:.6f}}}{{{v[0]:.6f}}}={rated["THD_pct"]:.5f}\%\]
<p>Read the source separately. The control samples a pure sine at the solver times and interpolates it onto the same grid. The largest source THD was {s["128"]:.6f}% at the coarser step and {s["256"]:.6f}% at the finer step. Check those numbers before assigning a small harmonic to a component. Subtracting THD percentages cannot separate sources.</p></section>
<section id="model"><h2>Compare the short and long records</h2>
<p>The {q["solver_runs"]} ngspice runs produced {q["windows"]} windows. Each input uses maximum time steps of 7.8125 and 3.90625 µs. The sweep stops at 50 ms and compares the final two 10 ms windows. The controls stop at 300 ms and compare the final two 100 ms windows. Each 1 kHz cycle has 256 interpolated samples.</p>
<table><thead><tr><th>Pickup peak</th><th>50 ms W</th><th>300 ms W</th><th>50 ms THD %</th><th>300 ms THD %</th><th>300 ms spread</th></tr></thead><tbody>{anchors}</tbody></table>
<p>Compare the highest and lowest of the four results at each duration. Allow 0.025 W in fundamental power and 0.025 percentage points in THD, using the <a href="../../simulation/output-stage-review.html#cb369">earlier settling limits</a> across both time steps. Of {q["span_pass"]+q["span_fail"]} pairs, {q["span_pass"]} passed and {q["span_fail"]} missed. This checks numerical spread. Long-term settling at other levels remains open.</p>
<h3>What changed in the model?</h3>
<p>Start with the <a href="../evidence/combined-offCguard-198.json">verified warm circuit</a>. Keep its six tube models, tone controls, output transformer, output feedback, 470 pF cable and 20 kΩ pickup source. Both channel volumes are full. Drive gain and tone controls are at midpoint. Close the effects jack normal connection. Hold the wet signal at zero.</p>
<p>Use mean supply values from the last 100 ms of that run. Hold B_MAIN at {rails["b_main"]:.3f} V, B_PRE at {rails["b_pre"]:.3f} V, B_EARLY at {rails["b_early"]:.3f} V and grid bias at {rails["bias_grid"]:.3f} V. Apply the modeled 6 V screen regulator drop to {rails["screen_limited"]+6:.3f} V. The result is {rails["screen_limited"]:.3f} V.</p>
<p>Replace the effects return with a fixed linear voltage gain. Divide the original return RMS voltage by the external send RMS voltage, \(3.586039/0.0362449\approx {q["return_ratio"]:.4f}\). This approximation omits phase shift, return clipping, supply sag, ripple, protection dynamics and transformer saturation. The effects-return gain is calibrated at one point. The exercise cannot isolate hum, switching pickup or the source of one harmonic.</p>
<p>The original <a href="../envelope.html#rating">protected model</a> gave {ref["fundamental_W"]:.5f} W and {ref["THD_pct"]:.5f}% THD in its final fine window at 11.026 mV peak. Use its four-window maximum for the original rating screen. Repeat the crossing brackets in the full model before changing bias or component values. Keep a speaker test separate from this resistor calculation.</p>
<p>See the <a href="../../../circuit-workflow/rosenberg.html#course">source lessons</a>, <a href="rated_signal.py">model reduction</a>, <a href="metrics.py">analysis</a> and <a href="verify.py">independent checks</a>.</p></section>
<section id="key"><h2>Vocabulary key</h2><dl>
<dt>Fundamental and harmonics</dt><dd>The applied tone is the fundamental. H2 through H10 are its second through tenth frequency multiples.</dd>
<dt>RMS and THD</dt><dd>Root mean square gives the heating equivalent of a voltage. Total harmonic distortion compares the combined harmonic voltage with the fundamental.</dd>
<dt>Compression and clipping</dt><dd>Compression reduces gain as the input rises. Clipping limits the output peaks.</dd>
<dt>Grid and cathode</dt><dd>The grid controls tube current. Its voltage is measured relative to the cathode.</dd>
<dt>Units</dt><dd>V, W, Ω, Hz, s and dB mean volts, watts, ohms, hertz, seconds and decibels. The prefixes k, m, µ and p mean thousand, thousandth, millionth and trillionth.</dd></dl>
</section></main></body></html>'''

if __name__=='__main__':
    q=json.loads((E/'results.json').read_text())
    (E/'distortion.svg').write_text(distortion(q))
    (E/'crests.svg').write_text(crests(q))
    (HERE/'index.html').write_text(render(q)+'\n')
