"""Draw the two opening comparisons and the insulated lug cross-check in SVG."""
from panel_fit import E,W,H,EAR,KNOB,CASE_R,load

INK='#ebf4fa'
PALE='#a3bed3'
GOLD='#ffc478'
BLUE='#4ae1eb'
PINK='#ff8992'
NIGHT='#081a2a'
CARD='#112a40'

def banner(title,h):
    return [f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1400 {h}" role="img">
<title>{title}</title>
<defs><pattern id="net" width="18" height="12" patternUnits="userSpaceOnUse">
<rect width="18" height="12" fill="#462d27"/><path d="M-9 6L0 0 18 12 27 6 M-9 6L0 12 18 0 27 6" stroke="#a9683f" stroke-width="1" fill="none"/></pattern></defs>
<rect width="1400" height="{h}" fill="{NIGHT}"/>
<g font-family="Arial, sans-serif"><text x="54" y="58" fill="{INK}" font-weight="bold" font-size="34">{title}</text>
<text x="1344" y="54" fill="{GOLD}" text-anchor="end" font-size="19" font-weight="bold" letter-spacing="2">FIT STUDY  /  NO DRILLING</text>"""]


def text(x,y,label,size=20,fill=INK,anchor='start',weight='normal'):
    return f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}">{label}</text>'


def circle(p,r,stroke,fill='none',width=.42):
    return f'<circle cx="{p[0]:.3f}" cy="{p[1]:.3f}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>'


def line(a,b,color,width):
    return f'<path d="M{a[0]:.3f} {a[1]:.3f} L{b[0]:.3f} {b[1]:.3f}" stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>'


def emit(x,name):
    (E/(name+'.svg')).write_text('\n'.join(x+['</g></svg>\n']))


def face(board,trial):
    x=banner('Ten controls in the reported opening',880)
    x.append(text(54,99,'Shaft side   /   All dimensions in mm   /   Same order and same 26 mm knobs in both views',21,PALE))
    for y0,tile,label,subtitle in [
        (205,board['comparisons']['original-0-0'],'01    Previous centers','42 mm pitch in each row    ·    4.41 mm between knobs'),
        (569,trial,'02    Wider stagger','48 mm pitch in each row    ·    7.24 mm between knobs')]:
        x.extend([text(54,y0-55,label,26,GOLD,weight='bold'),
            text(1344,y0-55,subtitle,22,PALE,'end')])
        x.append(f'<rect x="86" y="{y0}" width="{4*W}" height="{4*H}" rx="1" fill="{CARD}" stroke="{PALE}" stroke-width="2"/>')
        for left in [86,86+4*(W-EAR)]:
            x.append(f'<rect x="{left}" y="{y0}" width="{4*EAR}" height="{4*H}" fill="url(#net)" />')
            x.append(text(left+62,y0+111,'31',21,INK,'middle','bold'))
        for k,(u,v) in tile['pos'].items():
            a,b=86+4*u,y0+4*v
            title=board['part_info'][k]['label'].replace('DIRTY','DRIVE')
            x.append(circle((a,b),4*KNOB,BLUE if k=='RV602' else PALE,NIGHT,2))
            x.append(line((a,b-46),(a,b-33),BLUE if k=='RV602' else GOLD,5))
            x.append(text(a,b+11,k,21,INK,'middle','bold'))
            x.append(text(a,y0-12 if v<26 else y0+241,title,19,BLUE if k=='RV602' else INK,'middle','bold'))
    x.append(text(54,855,'307 × 53 rectangular screen   /   Shaded end strips are reserved   /   Text identifies parts only',20,PALE))
    emit(x,'control-stagger')


def joints(board,trial,tails):
    x=banner('Check the insulated ends behind RV1',820)
    x.append(text(54,98,'Projection through the face. Keep this view when comparing the two cases. The solder-side view is reversed.',21,PALE))
    for left,plan,wires,name,claim,ink in [(42,board['comparisons']['original-0-0'],None,
            '01    Old centers, straight lugs','0.55 mm overlap with a 4 mm joint',PINK),
            (714,trial,tails,'02    Wider stagger, bodies turned','0.28 mm left with angled 6 mm tails',BLUE)]:
        x.append(f'<rect x="{left}" y="137" width="644" height="596" rx="18" fill="{CARD}"/>')
        x.append(text(left+32,186,name,25,INK,weight='bold'))
        x.append(text(left+32,224,claim,22,ink))
        ox,oy=plan['pos']['RV1']
        x.append(f'<g transform="translate({left+208} 375) scale(9.4) translate({-ox} {-oy})">')
        for k in ['RV1','RV4']:
            c=plan['pos'][k]
            x.append(circle(c,CASE_R,PALE,NIGHT,.30))
            x.append(text(c[0],c[1]+.7,k,2.4,INK,'middle','bold'))
        for k,i,a,b in plan['segments']:
            if k!='RV1':continue
            x.extend([line(a,b,GOLD,4),line(a,b,'#3e2e27',.2)])
            if wires:
                end=next(f[3] for f in wires if f[0]==k and f[1]==i)
                x.append(line(b,end,BLUE,4))
                x.append(line(b,end,'#055462',.24))
            x.append(circle(b,1.4,NIGHT,GOLD,.12))
            x.append(text(b[0],b[1]+.62,str(i),1.75,NIGHT,'middle','bold'))
        x.append('</g>')
    x.extend([text(54,781,'Gold shows the physical Alpha lugs. Cyan shows the wire tails. The table includes the fit allowances.',21,PALE)])
    emit(x,'control-joints')


if __name__=='__main__':
    board=load(E/'panel-fit.json')
    trial=board['grid']['0-4']['best']
    wires=load(E/'panel-tails.json')
    held=next(r for r in wires['sensitivity'] if r['angle_deg']==30 and r['sleeve_mm']==4
        and r['aim_error_deg']==5 and r['length_mm']==6)
    assert round(held['min_mm'],2)==.28
    assert round(board['comparisons']['original-0-0']['near_body'][0],2)==-.55
    assert round(trial['limits_mm']['knob_gap']+1,2)==7.24
    face(board,trial)
    joints(board,trial,next(r['wires'] for r in wires['direct'] if r['angle_deg']==30))
