"""Draw the copper from the staged geometry in Power board millimeters."""
from bank import HERE,read,E
from fit import frame,shape
from wide import SELECTED,segments
from html import escape

def drawing():
    d=read(E/'rotated-native.json')['route']['tilt']
    pos=d['axis']
    raw='#7c509a'; branch='#006f83'; gnd='#375e82'; warm='#af4514'
    s=['<svg xmlns="http://www.w3.org/2000/svg" width="1290" height="960" viewBox="146 44 86 64" role="img" aria-labelledby="title desc">',
       '<title id="title">Two discharge strings on the Power board</title>',
       '<desc id="desc">Top view. The teal branch starts at positive C30 and ends at R546. The violet branch joins C29 to R501. The previous red dashed link is removed.</desc>',
       '<style>text{font-family:Arial,sans-serif;font-weight:600}polyline{stroke-linejoin:round;stroke-linecap:round}</style>',
       '<rect x="146" y="44" width="86" height="64" fill="#f8fbfe"/>']
    def label(x,y,z,h=1.3,c='#173b57',align='middle'):
        s.append(f'<text x="{x}" y="{y}" font-size="{h}" fill="{c}" text-anchor="{align}">{escape(z)}</text>')
    def rect(x,y,w,h,r,fill,stroke='none',edge=.13,turn=0):
        s.append(f'<rect x="{x-w/2}" y="{y-h/2}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{edge}" transform="rotate({turn} {x} {y})"/>')
    def path(points,c,w,fill='none',extra=''):
        pts=' '.join(f'{x:.5f},{y:.5f}'for x,y in points)
        s.append(f'<polyline points="{pts}" stroke="{c}" stroke-width="{w}" fill="{fill}" {extra}/>')
    label(148,47.35,'POWER  /  TWO DISCHARGE STRINGS',1.7,align='start')
    label(230,47.35,'Front ↑   ·   mm',1.35,align='end')
    rect(189,76.5,82,55,0,'white','#9cb5c7')
    for x in range(150,230,5):path([(x,49),(x,104)],'#e4eef5',.06)
    for y in range(50,103,5):path([(148,y),(230,y)],'#e4eef5',.06)
    for x,ref in [(184.67,'C29'),(211.53,'C30')]:
        rect(x,61.50126,23,23,11.5,'#e3eff6','#3c6b90',.14)
        rect(x,61.50126,11,1.3,.65,'white','#4b718e',.12)
        label(x,71.55,ref,1.86)
    path([(187.4,49),(187.4,53.8),(184.6,56.6)],raw,.9)
    path([(184.625,56.5),(188.5,56.5),(193.125,51.875),(203.875,51.875),(208.5,56.5),(211.5,56.5)],raw,.9)
    path([(155.625,87),(171.375,71.25),(171.375,68.65),(171.375,64),(181.375,54),(184.625,54),(184.625,56.5)],raw,.9)
    path([(184.625,56.5),(181.5,56.5),(176.25,61.75),(176.25,72),(179.25,75),pos[:2]],raw,.9)
    for _,_,width,a,b in segments(SELECTED):path((a,b),branch,width)
    path([(155.625,87),(155.625,100)],'#cb5734',.37,extra='stroke-dasharray=".7 .49"')
    label(191,81.0,'1.00 mm on In3 to R546.1',1.38,branch)
    label(162.4,93.2,'Remove F.Cu',1.23,warm)
    path([(156.5,93.9),(159.75,93.9)],warm,.12)
    label(196.8,50.65,'Charging feed',1.2,raw)
    label(158.9,69,'To R501.1',1.23,raw)
    path([(162,69.6),(164,73),(164,77.75)],raw,.11)
    for x in (184.67,211.53):
        for h,c in [(-5,raw),(5,gnd)]:
            rect(x,61.50126+h,4,4,.25 if h<0 else 2,'white',c,.23)
            label(x,62.11+h,'+'if h<0 else '−',1.98,c)
    for k,p in [('D510',pos),('D511',(171.375,68.65,97))]:
        xy=frame(*p)
        path([xy(0,0),xy(15.24,0)],'#864824',.5)
        path(shape(p,5.2,2.7).exterior.coords,'#9d3a11',.14,'#f39763')
        rect(*xy(0,0),2.3,2.3,0,'white',raw,.19,-p[2])
        rect(*xy(15.24,0),2.3,2.3,1.15,'white',warm,.17)
        x,y=xy(0,0)
        label(x,y+.4,'K',1.08,raw)
    label(192.15,68.1,'D510',1.2,warm)
    label(166.25,61.8,'D511',1.2,warm)
    for y,refs,color in [(87,['R501','R544','R545','R502'],raw),(100,['R546','R547','R548','R549'],branch)]:
        path([(155.68,y),(224.92,y)],'#608196',.3)
        for j,ref in enumerate(refs):
            x=155.68+18*j
            rect(x+7.62,y,9,3.9,.44,'#f2f7fa','#6888a4')
            label(x+7.62,y+.47,ref,1.36)
            for n in (0,1):
                tone=color if j==0 and n==0 else gnd if n==1 and j==3 else '#758b9d'
                rect(x+15.24*n,y,1.8,1.8,.9,'white',tone,.21)
        label(228,y+.38,'GND',1.04,gnd)
    label(148,106.5,'Each row   ·   4 × 220 kΩ',1.23,align='start')
    path([(218,106),(228,106)],'#1f4865',.17)
    for x in (218,228):path([(x,105.6),(x,106.4)],'#1f4865',.17)
    label(223,105.55,'10 mm',1.12)
    s.append('</svg>')
    return '\n'.join(s)+'\n'


if __name__=='__main__':(E/'bank.svg').write_text(drawing())
