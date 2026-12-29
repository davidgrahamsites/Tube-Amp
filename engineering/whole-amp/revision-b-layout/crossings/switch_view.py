"""Show the two DB_CH routes at the same scale. Draw selected copper only."""
from board import B
from button_path import NET,routes


def render(d,data,trial):
    ink,aqua,amber,ground='#ffffff','#41ddea','#ffb55e','#fe83a7'
    signals=routes() if trial else [o for o in d.tracks+d.vias if o.net==NET]
    ref=[data['reference']['trial']] if trial else data['reference']['current']
    title='One-via DB_CH trial' if trial else 'Original DB_CH path'
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="268 4 48 26" role="img">',
         '<title>'+title+'. Dotted pink lines indicate distance to the nearest ground hole.</title>',
         '<rect x="268" y="4" width="48" height="26" fill="#000"/>']
    def stroke(a,b,color,width,dash=''):
        pattern=f'stroke-dasharray="{dash}"' if dash else ''
        out.append(f'<path d="M{a[0]} {a[1]} L{b[0]} {b[1]}" stroke="{color}" {pattern} stroke-linecap="round" stroke-width="{width}"/>')
    def label(x,y,text,color):
        out.append(f'<text x="{x}" y="{y}" fill="{color}" font-size="1.85" font-family="Arial,sans-serif" font-weight="bold" paint-order="stroke" stroke="#000" stroke-width=".38" text-anchor="middle">{text}</text>')
    def hole(x,y,r,bore,color):
        out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/><circle cx="{x}" cy="{y}" r="{bore}" fill="#000"/>')
    for row in ref:
        stroke(row['signal_mm'],row['ground_mm'],ground,.16,'.1 .37')
        a,b=row['ground_mm']
        out.append(f'<circle cx="{a}" cy="{b}" r="1.26" stroke="{ground}" stroke-width=".12" fill="none"/>')
        u,=[q for q in d.pads+d.vias if q.name==row['ground']]
        if '.' in row['ground']:
            k,pin=row['ground'].split('.')
            shape,=[q for q in d.xy['parts'][k]['pads'] if q[0]==pin]
            w,h,r,dx,dy=shape[4:9]
            assert dx==dy
            out.append(f'<rect x="{a-w*.5}" y="{b-h*.5}" width="{w}" height="{h}" rx="{r}" fill="{ground}"/>')
            out.append(f'<circle cx="{a}" cy="{b}" r="{dx*.5}" fill="#000"/>')
        else:
            out.append(f'<circle cx="{a}" cy="{b}" r="{u.radius}" stroke="{ground}" stroke-width=".16" fill="none"/>')
    for q in d.tracks:
        if q.net=='CLK_CH':stroke(*q.core.coords,amber,q.radius*2)
    for q in signals:
        if q.layer=='*':hole(*q.core.coords[0],q.radius,.2,aqua)
        else:stroke(*q.core.coords,aqua,q.radius*2,'.69 .51' if q.layer==B else '')
    for name in ('R303','R304','C301'):
        pin,=[q for q in d.xy['parts'][name]['pads']if q[1]==NET]
        _,_,a,b,w,h,r,dx,dy,_=pin
        if dx:hole(a,b,r,dx*.5,aqua)
        else:out.append(f'<rect x="{a-w*.5}" y="{b-h*.5}" width="{w}" height="{h}" rx="{r}" fill="{aqua}"/>')
    label(273.48,6.55,'R303.2',ink)
    label(284.25,10.2,'R304.1',ink)
    label(309.7,28.25,'C301.1',ink)
    label(277.6,22.7,'CLK_CH',amber)
    for p in ref:
        x,y=(293.9,10.8) if trial else (298.4,23.4) if p['signal_mm'][0]>290 else (279.55,18.8)
        label(x,y,f'{p["distance_mm"]:.2f} mm',ground)
    return '\n'.join(out+['</svg>',''])
