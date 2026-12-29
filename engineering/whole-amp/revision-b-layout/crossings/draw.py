"""Render only the copper and courtyard features used by the two rejection examples."""
from html import escape
from shapely import box
import json
import sys
import board
import switch_view
from board import F,B,HERE
from local import DONORS,trial

T=HERE/'evidence'
INK='#fffffe'
AQUA='#4ce4f3'
COPPER='#ffbb5a'
PROBE='#fc6297'
NEAR='#a1b4d8'


def figure(boards,tag,net,region,refs,base,proposal):
    d=boards[tag]
    x,y,w,h=region
    what,center,angle=proposal
    p,across,along,r,bw,bh=trial(boards[what[1]],what[2])
    k=region[2]/480
    text=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {h}" role="img">',
          '<title>'+escape(net)+' overlay. Dashed cyan shows the back path. Pink shows trial lands.</title>',
          f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="black"/>']
    area=box(x,y,x+w,y+h)
    def rect(cx,cy,u,v,curve,color,alpha,stroke,line,dash=''):
        key=f'stroke-dasharray="{dash}"'if dash else ''
        text.append(f'<rect x="{cx-u/2:.6f}" y="{cy-v/2:.6f}" width="{u}" height="{v}" rx="{curve}" fill="{color}" fill-opacity="{alpha}" stroke="{stroke}" stroke-width="{line}" {key}/>')
    def label(px,py,word,color):
        text.append(f'<text x="{px}" y="{py}" text-anchor="middle" stroke="#000" stroke-width="{k*5}" paint-order="stroke" fill="{color}" font-family="Arial,sans-serif" font-size="{20*k}" font-weight="bold">{escape(word)}</text>')
    for t in d.tracks:
        if t.layer!=F or not t.core.intersects(area):continue
        (a,b),(u,v)=t.core.coords
        shade=AQUA if t.net==net else COPPER if t.net==base else '#334967'
        text.append(f'<path d="M{a} {b} L{u} {v}" stroke="{shade}" stroke-linecap="round" stroke-width="{2*t.radius}"/>')
    for key,part in d.xy['parts'].items():
        if not area.intersects(box(*part['box'])):continue
        for pin,n,a,b,u,v,curve,*_ in part['pads']:
            shade=AQUA if n==net else COPPER if n==base else '#617ca5'
            rect(a,b,u,v,curve,shade,.78,shade,.025)
        if key in refs:
            a,b,u,v=part['box']
            rect((a+u)/2,(b+v)/2,u-a,v-b,.015,NEAR,.08,INK,.038)
    for t in d.tracks:
        if t.net!=net or t.layer!=B:continue
        (a,b),(u,v)=t.core.coords
        text.append(f'<path d="M{a} {b} L{u} {v}" stroke="{AQUA}" stroke-dasharray=".18 .14" stroke-width=".075"/>')
    for v in d.vias:
        if not area.intersects(v.core):continue
        a,b=v.core.coords[0]
        color=AQUA if v.net==net else COPPER if v.net==base else NEAR
        text.append(f'<circle cx="{a}" cy="{b}" r="{v.radius}" stroke="{color}" stroke-width=".04" fill="none"/>')
        text.append(f'<circle cx="{a}" cy="{b}" r=".2" fill="black" stroke="{color}" stroke-width=".025"/>')
    a,b=center
    text.append(f'<g transform="translate({a} {b}) rotate({angle})">')
    for c in [-p/2,p/2]:rect(c,0,along,across,r,PROBE,.68,PROBE,.028)
    rect(0,0,bh,bw,0,PROBE,.08,PROBE,.044,'.14 .08')
    text.append('</g>')
    for ref,at in refs.items():
        label(*at,ref,INK)
        for pin,_,a,b,*rest in d.xy['parts'][ref]['pads']:label(a,b+.09,pin,INK)
    text.append('</svg>')
    return '\n'.join(text)+'\n'


def group(v):
    js={}
    for tag,data in v['boards'].items():
        js[tag]=dict(layers=data['layers'],trials=[{
          **{k:p[k]for k in ['remove','plane_losses','count','total_mm','overlap','no_layer','shorted_nets','destinations']},
          'nets':len(p['nets']),'example':p['examples'][:1]}for p in data['trials']])
    return 'window.renegadeCrossings='+json.dumps(js,ensure_ascii=False,separators=(',',':'))+';\n'


def make():
    v=board.read(T/'comparison.json')
    boards={x:board.Board(x)for x in board.SOURCES}
    stop,=[x for x in v['scan'] if x['net']=='STOP_GATE']
    q=stop['tests'][0]['overlaps'][0]
    return {'bias.svg':figure(boards,'reverb','BIAS_E',(69.95,19.69,6.4,7.2),
              {'Q632':(74.4,20.57),'R637':(73.09,26.47)},'BIAS_ABC',(DONORS[2],v['link'][2]['center_mm'],90)),
            'stop.svg':figure(boards,'power','STOP_GATE',(302.3,38.83,6.4,7.2),
              {'R232':(306.78,44.72),'R233':(306.98,42.32)},'FIVE_TRIP',(DONORS[0],q['center_mm'],q['angle'])),
            'switch.svg':switch_view.render(boards['power'],v,False),
            'trial.svg':switch_view.render(boards['power'],v,True),
            'layers.js':group(v)}


if __name__=='__main__':
    for key,data in make().items():
        if '--save'in sys.argv:(T/key).write_text(data)
        assert (T/key).read_text()==data
        print('draw.py',key,len(data))
