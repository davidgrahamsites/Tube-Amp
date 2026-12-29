"""Read the two review PCBs directly without opening a KiCad application."""
from pathlib import Path
from hashlib import sha256
import re,json,math
import sexpdata

HERE=Path(__file__).resolve().parent
L=HERE.parent
P=L/'power-review/power/PowerControl_B.kicad_pcb'
M=L/'wide-review/main/Main_B.kicad_pcb'
FILES=dict(power=P,main=M,pr=L/'evidence/power-review.json',mr=L/'evidence/wide-review.json',
   tray=L/'fit/trial.json',fit=L/'evidence/fit.json',vents=L/'fit/vent/evidence/wide.json',
   parts=L/'can-parts/sources.json',heat=L/'reservoir-heat.html',base=L/'evidence/reservoir-heat.json',
   trials=L/'evidence/reservoir-inputs.js',port=L/'evidence/review-cans-shielded-0.5-102-drive-64.json',
   paired=L/'evidence/review-can-sides.json',settings=HERE/'limits.json')


def digest(file):return sha256(file.read_bytes()).hexdigest()
def read(file):return json.loads(file.read_bytes())
def items(x,k):return [q for q in x[1:]if isinstance(q,list)and str(q[0])==k]
def sub(x,k):return items(x,k)[0][1:]


def features(path):
    source=path.read_text()
    refs={}
    for block in re.findall(r'\n\t\(footprint "[\s\S]*?\n\t\)',source):
        x=sexpdata.loads(block)
        tags={q[1]:q[2]for q in items(x,'property')}
        r=tags['Reference']
        assert r not in refs and sub(x,'layer')==['F.Cu']
        pos=sub(x,'at')
        ox,oy=pos[:2]
        angle=math.radians(-pos[2]) if len(pos)>2 else 0.
        cs,sn=math.cos(angle),math.sin(angle)
        def rotate(v):
            a,b=v[:2]
            return (round(ox+cs*a-sn*b,6),round(oy+sn*a+cs*b,6))
        points=[]
        for kind in ('line','rect','circle'):
            for q in items(x,'fp_'+kind):
                if sub(q,'layer')!=['F.CrtYd']:continue
                if kind=='circle':
                    u,v=rotate(sub(q,'center'))
                    radius=math.dist(sub(q,'center'),sub(q,'end'))
                    points.extend([(u-radius,v-radius),(u+radius,v+radius)])
                else:points.extend([rotate(sub(q,'start')),rotate(sub(q,'end'))])
        assert points and abs((angle/(math.pi/2))%1)<1.e-6
        xs,ys=zip(*points)
        pins=[]
        for q in items(x,'pad'):
            if q[1]:
                pins.append(dict(number=q[1],xy=rotate(sub(q,'at')),
                   net=sub(q,'net')[-1]if items(q,'net')else '',drill=sub(q,'drill')[0]if items(q,'drill')else None))
        box=[min(xs),min(ys),max(xs),max(ys)]
        refs[r]=dict(value=tags['Value'],court=box,pads=pins,land=x[1],
                     descr=sub(x,'descr')[0]if items(x,'descr')else '')
    assert len(refs)==source.count('\n\t(footprint "')
    cuts={}
    for block in re.findall(r'\n\t\(gr_circle[\s\S]*?\n\t\)',source):
        a=sexpdata.loads(block)
        if sub(a,'layer')==['Edge.Cuts']:
            c=tuple(sub(a,'center'))
            cuts[c]=math.dist(c,sub(a,'end'))
    return refs,cuts


def load():
    keys={k:digest(p)for k,p in FILES.items()}
    d={k:read(p)for k,p in FILES.items() if p.suffix=='.json'}
    assert keys['power']==d['pr']['board_hash'] and keys['main']==d['mr']['board_hash']
    assert not any(d[k]['release']or d[k]['hardware_verified']for k in ('pr','mr','fit','vents','base'))
    assert d['fit']['settings']==d['tray']
    d['power'],blank=features(P)
    d['main'],d['cuts']=features(M)
    assert not blank and len(d['cuts'])==2 and len(d['power'])==212 and len(d['main'])==140
    d['heat']=FILES['heat'].read_text()
    d['trials']=json.loads(FILES['trials'].read_text().strip().split('=',1)[1].rstrip(';'))
    d['sha256']=keys
    return d
