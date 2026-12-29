"""Draw voltage THD and crest shapes from the analyzed sweep. No simulator calls."""
from math import log10

COLORS={'clean':'#19568a','drive':'#ab3a1c'}
def last(r):
    return r['runs'][-1]['windows'][-1]

def svg(title,width,height,parts):
    return f'<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{title}" viewBox="0 0 {width} {height}" width="{width}" height="{height}"><title>{title}</title><rect width="100%" height="100%" fill="#f8fafc"/><g font-family="system-ui,sans-serif" font-size="15" fill="#192f47">'+''.join(parts)+'</g></svg>'

def distortion(q):
    def x(p):return 86+760*log10(p/.05)/log10(800)
    def y(t):return 346-275*log10(t/.15)/log10(200)
    parts=['<text x="20" y="29" font-weight="700">Voltage THD, %</text>']
    for p in (.05,.1,.2,.5,1,2,5,10,20,40):
        u=x(p)
        parts.append(f'<path d="M{u} 60V346" stroke="#dde5eb"/><text x="{u}" y="372" text-anchor="middle">{p:g}</text>')
    for t in (.2,.5,1,2,5,10,20):
        v=y(t)
        strong=t in (1,5)
        parts.append(f'<path d="M86 {v}H846" stroke="{("#687d93" if strong else "#dde5eb")}" stroke-dasharray="{("5 4" if strong else "none")}"/><text x="70" y="{v+5}" text-anchor="end">{t:g}</text>')
    parts.append('<text x="470" y="405" text-anchor="middle">Fundamental power into 8 Ω, W</text>')
    for i,(channel,color) in enumerate(COLORS.items()):
        rows=[s for s in q['sweep'] if s['channel']==channel]
        coords=[(x(last(s)['fundamental_W']),y(last(s)['THD_pct'])) for s in rows]
        points=' '.join(f'{a:.1f},{b:.1f}' for a,b in coords)
        parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.5" stroke-dasharray="{("6 4" if i else "none")}"/>')
        for (a,b),s in zip(coords,rows,strict=True):
            title=f'{s["input_mVpk"]:g} mV peak, {last(s)["fundamental_W"]:.5f} W, {last(s)["THD_pct"]:.4f}%'
            if i:parts.append(f'<rect x="{a-3.3}" y="{b-3.3}" width="6.6" height="6.6" fill="{color}"><title>{title}</title></rect>')
            else:parts.append(f'<circle cx="{a}" cy="{b}" r="4.3" fill="#fff" stroke="{color}" stroke-width="2.5"><title>{title}</title></circle>')
        parts.append(f'<text x="{515+i*170}" y="29" font-weight="700" fill="{color}">{channel.title()} · {("squares" if i else "circles")}</text>')
    return svg('Distortion versus power at 1 kHz. Both scales are logarithmic.',910,422,parts)

def crests(q):
    parts=[]
    for i,channel in enumerate(COLORS):
        left=58+i*452
        rows=[s for s in q['sweep'] if s['channel']==channel]
        a=next(s for s in rows if s['input_mVpk']==(2 if i==0 else .13))
        b=next(s for s in rows if s['input_mVpk']==(11.026 if i==0 else .72))
        c=rows[-1]
        parts.append(f'<text x="{left}" y="29" font-size="17" font-weight="700">{channel.title()} · normalized voltage</text>')
        for amp in (-1,0,1):
            y=165-110*amp
            parts.append(f'<path d="M{left} {y} h389" stroke="#b2c3d6"/><text x="{left-10}" y="{y+6}" text-anchor="end">{amp}</text>')
        for x,k in [(0,"0"),(.5,"0.5"),(1,"1 ms")]:
            parts.append(f'<text x="{left+385*x}" y="298" text-anchor="middle">{k}</text>')
        for j,(s,color) in enumerate(zip((a,b,c),('#687b8c','#19568a','#ab3a1c'),strict=True)):
            wave=s['runs'][-1]['phase_average_V']
            peak=max(map(abs,wave))
            coords=' '.join(f'{left+k*388/256:.1f},{165-110*v/peak:.1f}' for k,v in enumerate(wave+[wave[0]]))
            parts.append(f'<polyline points="{coords}" stroke="{color}" fill="none" stroke-width="{3-j*.4}"/><text x="{left+124*j}" y="330" fill="{color}" font-weight="700">{s["input_mVpk"]:g} mV</text>')
    return svg('Output voltage, each trace divided by its own peak. Labels give pickup peak voltage.',930,352,parts)
