"""Plot the old and new U1B copper directly from the two native readbacks."""
from pathlib import Path
from hashlib import sha256
import json,sys
HERE=Path(__file__).resolve().parent
DEST=HERE/'evidence/route.svg'
COLORS={'FB':'#ff9957','EQMID':'#6be3ff','COMP':'#c1a4ff','GND':'#c9d2dc'}
def data(name,folder):
    d=HERE.parent/folder
    p=d/('reader/evidence' if name=='T05-G' else 'evidence')/'copper.js'
    b=json.loads(p.read_text().split('=',1)[1].strip().rstrip(';'))
    assert b['revision']==name and b['hash']==sha256((d/'board/T05_Return.kicad_pcb').read_bytes()).hexdigest()
    return b
def render():
    g=data('T05-G','revision-g')
    h=data('T05-H','feedback-layout')
    assert g['parts']['U1']['pins']['6']=='EQMID' and h['parts']['U1']['pins']['6']=='FB'
    svg=['''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1110 390" role="img" aria-labelledby="caption">
<title id="caption">U1B layout change. The G front direct link is replaced by R219 on the H front. The FB via reaches R220 and C148 on the H rear.</title>
<rect width="1110" height="390" fill="#000"/>
<g font-family="Arial,sans-serif" fill="#fff">''']
    def label(x,y,t,size=17,c='white'):
        svg.append(f'<text x="{x:g}" y="{y:g}" text-anchor="middle" fill="{c}" font-size="{size}" font-weight="bold">{t}</text>')
    for i,(b,z,heading,xc) in enumerate(((g,0,'G  /  Original front',37.45),(h,0,'H  /  Revised front',37.45),(h,7,'H  /  Rear, viewed from below',35.3))):
        cx=185+i*370
        scale=33
        def x(a):return cx+(a-xc)*scale*(1 if z==0 else -1)
        def y(a):return 186+(a-31.45)*scale
        label(cx,33,heading,19)
        svg.append(f'<clipPath id="v{i}"><rect x="{cx-175}" y="55" width="350" height="253" rx="6"/></clipPath><g clip-path="url(#v{i})">')
        svg.append(f'<rect x="{cx-175}" y="55" width="350" height="253" rx="6" fill="#000" stroke="#566879" stroke-width="2"/>')
        for n,l,w,a,c in b['tracks']:
            if l!=z or n not in COLORS or max(a[0],c[0])<xc-5.5 or min(a[0],c[0])>xc+5.5:continue
            if n=='GND' and (not z or {tuple(a),tuple(c)}!={(33.525,32.625),(33.525,34.27)}):continue
            svg.append(f'<path d="M{x(a[0]):.3f} {y(a[1]):.3f} L{x(c[0]):.3f} {y(c[1]):.3f}" stroke="{COLORS[n]}" stroke-width="{scale*w}" stroke-linecap="round"/>')
        for r in (('U1',) if i==0 else ('U1','R219') if i==1 else ('R220','C148')):
            obj=b['parts'][r]
            assert (obj['pose'][3:]==['B'])==(z==7)
            for num,a,v,w,t,rnd,*_ in obj['pads']:
                net=obj['pins'][num]
                col=COLORS.get(net,'#475565') if r!='U1' or num in ('6','7') else '#475565'
                xx=x(a)-scale*w/2
                yy=y(v)-scale*t/2
                svg.append(f'<rect x="{xx:.3f}" y="{yy:.3f}" width="{scale*w}" height="{scale*t}" rx="{scale*rnd}" fill="{col}"/>')
                if r!='U1' or num in ('6','7'):label(x(a),y(v)+5,num,14,'#0b1424')
        if i<2:
            label(x(36),y(28.42),'U1B',17)
            if i==0:label(x(40.55),y(31.15),'Link',15,COLORS['EQMID'])
            else:label(x(40.72),y(29.3),'R219',16)
        else:
            label(x(35.9),y(29.5),'R220',17)
            label(x(34.3),y(31.96),'C148',16)
        for n,a,v,d,dr in b['vias']:
            if n=='FB' or (i==2 and (a,v)==(33.525,34.27)):
                svg.append(f'<circle cx="{x(a):.3f}" cy="{y(v):.3f}" r="{scale*d/2}" fill="{COLORS[n]}"/><circle cx="{x(a):.3f}" cy="{y(v):.3f}" r="{scale*dr/2}" fill="#000"/>')
                if n=='FB':label(x(a-1.54 if i==1 else a+.83),y(v)+5,'Via',14,COLORS[n])
        svg.append('</g>')
        label(cx,332,('Pin 6 shares the output net','R219 separates pins 6 and 7','R220 and C148 return to ground')[i],16)
    for i,n in enumerate(COLORS):
        u=218+i*218
        svg.append(f'<rect x="{u-63}" y="361" width="25" height="8" rx="3" fill="{COLORS[n]}"/>')
        label(u+12,371,n,16,COLORS[n])
    return '\n'.join(svg+['</g></svg>',''])
if __name__=='__main__':
    assert __debug__
    result=render()
    if '--check' in sys.argv:assert result==DEST.read_text()
    else:DEST.write_text(result)
