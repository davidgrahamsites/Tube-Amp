"""Draw the two measured spectra from the synthetic frequency-folding test."""
from math import log10


def alias_chart(results):
    fs = results['cases']
    parts = ['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 425" role="img" aria-labelledby="title desc">
<title id="title">Where did the third harmonic go?</title>
<desc id="desc">At 96 thousand samples per second, 45 kHz remains visible. At 48 thousand it appears at 3 kHz. Each row has the same 15 kHz reference.</desc>
<style>text{font:17px system-ui,sans-serif;fill:#d5e6f7}.head{font-size:20px;font-weight:700;fill:white}.value{fill:#f9bf79;font-weight:700}.carrier{fill:#85d9f4;font-weight:600}</style>
<rect width="760" height="425" rx="12" fill="#102438"/>''']
    def xpos(f):
        return 76 + 13*f/1000
    for case,top in zip((fs[1],fs[0]),(38,224),strict=True):
        nyquist = case['fs_Hz']/2
        end = xpos(nyquist)
        base = top+119
        parts.append(f'<text class="head" x="28" y="{top}">{case["fs_Hz"]//1000} ksample/s</text>')
        if nyquist == 24000:
            parts.append(f'<rect x="{end}" y="{top+12}" width="{700-end}" height="107" fill="#263d52"/>')
            parts.append(f'<text x="535" y="{top+74}" text-anchor="middle">Outside the sampled band</text>')
        for db in (0,-20,-40):
            y=top+39-db*2
            parts.append(f'<path d="M76 {y}H{end}" stroke="#536e84" stroke-dasharray="4 4"/>')
            parts.append(f'<text x="63" y="{y+5}" text-anchor="end">{db}</text>')
        for freq in range(0,int(nyquist)+1,12000):
            parts.append(f'<text x="{xpos(freq)}" y="{base+25}" text-anchor="middle">{freq//1000}</text>')
        for i,(freq,mag) in enumerate(zip(case['lines_Hz'],case['rms'],strict=True)):
            x=xpos(freq)
            db=20*log10(mag/case['rms'][0])
            y=top+39-db*2
            color = "#f9bf79" if i else "#85d9f4"
            label = "value" if i else "carrier"
            parts.append(f'<path d="M{x} {base}V{y}" stroke="{color}" stroke-width="5"/>')
            parts.append(f'<circle cx="{x}" cy="{y}" r="5" fill="{color}"/>')
            parts.append(f'<text class="{label}" x="{x}" y="{y-11}" text-anchor="middle">{freq//1000} kHz</text>')
        parts.append(f'<path d="M76 {top+26}V{base}H{end}V{top+26}" fill="none" stroke="#9cafbf"/>')
    parts.append('<text x="32" y="404">Level in dBc</text><text x="720" y="404" text-anchor="end">Frequency in kHz</text></svg>')
    return '\n'.join(parts)+'\n'
