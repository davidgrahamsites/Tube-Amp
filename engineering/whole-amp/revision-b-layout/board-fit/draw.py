"""Render a dimensioned plan and Reverb projection directly from checked coordinates."""
from html import escape
from math import atan2,sin,cos

BG='#000000';TRAY='#0b1d2c';WHITE='#f3f8fe';LIT='#c4d8e8';LINE='#517088'
POWER='#ffba6c'; MAIN='#6edbe6'; RED='#ff8d8a';VIOLET='#ceb5ff';FILL='#203c51'


def f(v):
    return f'{v:.5f}'.rstrip('0').rstrip('.')or '0'


class Sheet:
    def __init__(self,title,desc,viewport,width):
        x,y,w,h=viewport
        self.rows=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{round(width*h/w)}" viewBox="{x} {y} {w} {h}" role="img" aria-labelledby="title desc">',
             f'<title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc>',
             '<g font-family="Arial,Helvetica,sans-serif" stroke-linejoin="round">']
        self.rect(x,y,x+w,y+h,BG,BG,0)

    def txt(self,x,y,s,c=WHITE,h=4.,anchor='start',bold=0):
        self.rows.append(f'<text x="{f(x)}" y="{f(y)}" fill="{c}" text-anchor="{anchor}" font-size="{h}" font-weight="{700 if bold else 400}">{escape(s)}</text>')

    def path(self,coords,c=LINE,w=.3,fill='none',dash=''):
        pts=' '.join(f'{f(x)},{f(y)}'for x,y in coords)
        dash=f' stroke-dasharray="{dash}"'if dash else ''
        self.rows.append(f'<polyline points="{pts}" fill="{fill}" stroke="{c}" stroke-width="{w}"{dash}/>')

    def rect(self,x,y,a,b,c=LINE,fill='none',w=.35,dash=''):
        self.path([(x,y),(a,y),(a,b),(x,b),(x,y)],c,w,fill,dash)

    def circle(self,x,y,r,c=WHITE,fill='none',w=.42):
        self.rows.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="{r}" fill="{fill}" stroke="{c}" stroke-width="{w}"/>')

    def dim(self,x,y,a,b,l=2.):
        self.path([(x,y),(a,b)],LIT,.27)
        for i,j,u,v in [(x,y,a,b),(a,b,x,y)]:
            t=atan2(v-j,u-i)
            self.path([(i+l*cos(t-.34),j+l*sin(t-.34)),(i,j),(i+l*cos(t+.34),j+l*sin(t+.34))],LIT,.42)

    def result(self):
        return '\n'.join(self.rows+['</g></svg>',''])


def plan(q):
    t=q['tray'];p=t['boards']['power'];m=t['boards']['main']
    geom=q['plug_trial']
    w,d,z=t['outside']
    s=Sheet('Three boards in the 440 by 130 mm tray',
        'Front datum above. Rear recess below. Power and Control is amber. The Main board is cyan. A violet bar shows the 7 mm Reverb slide. All dimensions in millimeters. Review only.',
        (-13,-31,474,258),1659)
    s.txt(0,-21,'01    /    TRAY PLAN',WHITE,6.3,bold=1)
    s.txt(440,-21,'MILLIMETERS     ·     CENTERED PLUG TRIAL SUPERSEDED',LIT,4.3,'end',1)
    for xx in [0,w]:s.path([(xx,0),(xx,-13)])
    for yy in [0,d]:s.path([(w,yy),(454,yy)])
    s.dim(0,-10,w,-10)
    s.rect(207,-14,233,-6,BG,BG)
    s.txt(220,-8.3,f(w),WHITE,5.5,'middle',1)
    s.dim(451,0,451,d)
    s.rect(443,60,459,70,BG,BG)
    s.txt(451,66.5,f(d),WHITE,4.7,'middle',1)
    s.rect(0,0,w,d,WHITE,TRAY,.62)
    s.path(t['inside'],LINE,.42)
    s.rect(*t['pocket'],RED,'#452b36',.48)
    s.txt(220,120,'REAR RECESS',RED,4.4,'middle',1)
    s.txt(220,126,'125.4 × 17',LIT,4.3,'middle')
    for name,b in t['blocks'].items():
        s.rect(*b,LIT,FILL,.42)
        for x in range(int(b[0])+3,int(b[2])-1,3):
            s.path([(x,b[1]+1),(x,b[3]-1)],LINE,.25)
        s.rect(b[0]+6,114,b[2]-6,122,FILL,FILL)
        s.txt((b[0]+b[2])/2,119.5,name,WHITE,4.3,'middle',1)
    for a in q['support']['rows']['main'].values():
        s.rect(*a['tab']['xy'],MAIN,'#214e63',.3)
    s.path(p['tray_outline'],POWER,1.05)
    s.path(m['tray_outline'],MAIN,.64,'none','2 1.3')
    (x0,x1),(y0,y1),_=geom['shell']['spans']
    s.rect(x0,y0,x1,y1,VIOLET,VIOLET,.2)
    for key in ('JR6','JR1','JR5'):
        c=geom['plugs'][key]
        s.rect(*c['xy'],VIOLET,'#382f57',.27)
        s.txt((c['xy'][0]+c['xy'][2])/2,c['center'][1]+1.1,key,VIOLET,3.5,'middle',1)
    for ref,v in p['mounts'].items():
        x,y=v['tray_xy']
        s.circle(x,y,3.45,POWER,'#493734',.45);s.circle(x,y,1.6,POWER,BG,.42)
    for ref,v in m['mounts'].items():
        x,y=v['tray_xy']
        s.circle(x,y,1.6,MAIN,'none',.7)
    for key,(x,y,label)in {'H1':(46,13,'H1 · Main H1'),'H2':(382,13,'H2 · Main H2'),
                      'H3':(377,98,'H3 · 1 mm offset'),'H4':(45,79,'H4 · new'),
                      'H5':(317,13,'H5'),'H6':(126,115,'H6')}.items():
        u,v=p['mounts'][key]['tray_xy']
        s.path([(u+(4 if x>u else -4),v),(x-1 if x>u else u-8,y-1.8)],POWER,.34)
        s.txt(x,y,label,POWER,4.35,bold=1)
    u,v=t['old_h4'][0]['tray']
    s.circle(u,v,1.6,RED,BG,.55)
    s.path([(u+1.6,v),(44,67)],RED,.45)
    s.txt(45,68.5,'Old H4',RED,4)
    s.txt(43,117.7,'Main H4',MAIN,4.3,bold=1)
    s.txt(4,139,'REAR   /   +Y',LIT,4.2,bold=1)
    s.txt(0,-3,'0, 0     FRONT    /    +X  →',LIT,4,bold=1)
    s.txt(80,31,'Power and Control',POWER,6.2,bold=1)
    s.txt(80,39,'398 × 123    /    upper face Z 12.60',LIT,4.3)
    s.txt(80,54,'Main',MAIN,6.2,bold=1)
    s.txt(80,62,'398 × 118    /    upper face Z 64.40',LIT,4.3)
    s.txt(80,83,'Reverb    /    upright',VIOLET,5.25,bold=1)
    s.txt(80,91,'X 9.75    Y 11    Z 7.70',LIT,4.25)
    s.path([(80,85),(69,85),(x1+1,85)],VIOLET,.38)
    for ref,row in q['vents']['axes'].items():
        x,y=row['axis']
        s.circle(x,y,q['vents']['diameter']/2,POWER,FILL,.4)
        s.circle(x,y,row['r'],MAIN,BG,.55)
        s.txt(x,y-3.5,ref,WHITE,3.6,'middle',1)
    s.txt(228.6,45,'Main vent axes',MAIN,4.55,'middle',1)
    s.txt(228.6,85,'Ø4 openings  ·  Ø23 cans',LIT,4.15,'middle')
    s.txt(288,39,'SUPPORT TRIAL',WHITE,4.5,bold=1)
    for j,(c,txt)in enumerate(((POWER,'Six lower supports   /   radius 3.45'),(MAIN,'Four removable wall tabs'),(VIOLET,'Plug boxes at the entrance'))):
        y=49+j*9
        s.path([(288,y-1.5),(300,y-1.5)],c,1.1)
        s.txt(304,y,txt,LIT,4.55)
    s.txt(288,82,'Compare the mount axes in plan.',WHITE,4.6,bold=1)
    s.txt(288,90,'Only H1 and H2 line up on both boards.',LIT,4.3)
    s.path([(0,144),(440,144)],LINE,.55)
    s.txt(0,154,'POWER MOUNT CENTERS   /   Ø3.20 BORES',POWER,5.,bold=1)
    for x,h in zip((0,24,95,164),('Hole','Board u, v','Tray X, Y','Main overlap')):
        s.txt(x,164,h,LIT,4.3,bold=1)
    for j,(ref,b)in enumerate(p['mounts'].items()):
        y=173+j*8.55
        descriptor=('H1 axis','H2 axis','H3 off by 1.00','No matching hole','Under JM902','Across step')[j]
        for x,txt,c in zip((0,24,95,164),(ref,*[',  '.join(map(f,b[k]))for k in ('board_xy','tray_xy')],descriptor),(POWER,WHITE,WHITE,LIT)):
            s.txt(x,y,txt,c,4.35,bold=(x==0))
    s.path([(221,152),(221,216)])
    s.txt(231,154,'H4    /    POWER SUPPORT SHIFT',WHITE,5.,bold=1)
    s.txt(231,164,'Position',LIT,4.3,bold=1)
    s.txt(276,164,'Board u, v',LIT,4.3,bold=1)
    s.txt(357,164,'Tray X, Y',LIT,4.3,bold=1)
    rows=t['old_h4']+[dict(local=p['mounts']['H4']['board_xy'],tray=p['mounts']['H4']['tray_xy'])]
    for j,(ref,b)in enumerate(zip(('Original','Guard','Disk','Current'),rows)):
        y=173+j*8.55
        for x,txt in zip((231,276,357),(ref,*[',  '.join(map(f,b[k]))for k in ('local','tray')])):
            s.txt(x,y,txt,POWER if j==3 else LIT,4.35,bold=(j==3))
    s.txt(231,215.75,'Shift +0.30 in Y from Disk. Keep this post independent.',WHITE,4.45,bold=1)
    return s.result()

def elevation(q):
    g=q['plug_trial'];p=g['plugs'];t=q['tray'];x0,y0,z0=g['shell']['origin']
    _,d,h=t['outside']
    s=Sheet('Reverb vertical position and connector approach',
       'A physical inward rotation projects board u toward the rear and board v upward. The separate Reverb trial raises JR1 to match JR5. The right view projects the adjacent board edges along Y.',
       (-8,-18,249,148),1494)
    s.txt(0,-10,'02   /   REVERB   ·   Y–Z PROJECTION',WHITE,3.6,bold=1)
    s.txt(152,-10,'X–Z APPROACH',WHITE,3.6,bold=1)
    s.txt(0,-4,'Front at left    /    rear at right    /    component side toward +X',LIT,2.4)
    s.txt(152,-4,'Connector boxes at entry    /    millimeters',LIT,2.4)
    s.rect(0,0,d,h,WHITE,TRAY,.3);s.rect(2,2,d-2,h-2,LIT,BG,.24)
    s.rect(y0,h-z0-72,y0+100,h-z0,VIOLET,'#231e42',.44)
    for ref,qb in t['boards'].items():
        y=qb['board_z']
        c=MAIN if ref=='main'else POWER
        limit=max(y for x,y in qb['tray_outline'])
        s.rect(3.25,h-y,limit,h-y+qb['thickness'],c,FILL,.25)
        s.txt(116.8,h-y-1,'Main' if ref=='main'else 'Power',c,2.5,'middle',1)
    for box in g['front_boxes'].values():
        a,b,c,d2=box
        s.rect(a+y0,h-z0-d2,c+y0,h-z0-b,'#8e84ab','#352d55',.17)
    for ref,pt in g['mounts'].items():
        _,y,z=pt['tray']
        s.circle(y,h-z,3.45,WHITE,FILL,.2);s.circle(y,h-z,1.6,LIT,BG,.18)
        s.txt(y-9 if y<60 else y+8,h-z+(.8 if z>40 else 5),ref,WHITE,2.3,'middle',1)
    for key,b in p.items():
        _,u,_,v=b['xy']
        a,c=b['z']
        s.rect(u,h-c,v,h-a,VIOLET,'#47366d',.35)
        s.txt((u+v)/2,h-(c+a)/2+.85,key,WHITE,2.15,'middle',1)
    s.txt(6,47,'+Z',LIT,2.5,'middle',1)
    s.path([(6,43),(6,32),(5,35),(6,32),(7,35)],LIT,.35)
    for u in (11,111):s.path([(u,85),(u,92)])
    s.dim(11,90,111,90,1.6)
    s.rect(53,88,69,92,BG,BG)
    s.txt(61,91,'100',WHITE,2.7,'middle',1)
    s.txt(3,91,'11',WHITE,2.7)
    s.txt(121,91,'+Y',LIT,2.7)
    s.dim(135,h-z0-72,135,h-z0,1.6)
    for z in (z0,z0+72):s.path([(130,h-z),(137,h-z)])
    s.rect(133,39,138,44,BG,BG);s.txt(135.5,42.5,'72',WHITE,2.7,'middle',1)
    a=150
    s.rect(a,0,a+80,h,TRAY,TRAY,.2)
    s.path([(a+80,2),(a+2,2),(a+2,h-2),(a+80,h-2)],LIT,.32)
    s.rect(a+x0-1.6,h-z0-72,a+x0,h-z0,VIOLET,'#56407b',.27)
    for ref,qb in t['boards'].items():
        z=qb['board_z'];x=qb['tray_outline'][0][0]
        c=MAIN if ref=='main'else POWER
        s.rect(a+x,h-z,a+80,h-z+qb['thickness'],c,FILL,.34)
        s.txt(a+57,h-z+6,ref.title()+'   Z '+f(z),c,2.35,'middle',1)
    for key in ('JR1','JR6'):
        b=p[key];u,_,v,_=b['xy']
        low,high=b['z']
        s.rect(a+u,h-high,a+v,h-low,VIOLET,'#47366d',.34)
        _,v0,_,v1=g['critical_native'][key]['body']
        s.rect(a+x0,h-z0-v1,a+u,h-z0-v0,VIOLET,'#342a4f',.24)
        s.txt(a+(u+v)/2,h-(high+low)/2+.8,'JR1 / 5' if key=='JR1'else 'JR6',WHITE,2.2,'middle',1)
    s.txt(a+43,8,'1.80 below roof',WHITE,2.65,bold=1)
    s.txt(a+43,16.5,'1.80 above Main',WHITE,2.65,bold=1)
    s.path([(a+42,7),(a+38,3)],LIT,.24)
    s.path([(a+42,16),(a+38,19.8)],LIT,.24)
    s.txt(a+38,42,'10.45 to Main tails',WHITE,2.5,bold=1)
    s.txt(a+38,47,'23.49 above Power',LIT,2.45)
    s.dim(a+x0,61,a+30.5,61,1.4)
    s.txt(a+20,58.7,'20.75',WHITE,2.6,'middle',1)
    s.txt(a+36,62,'Face to board edge',LIT,2.45)
    s.txt(a+7,90.5,'Watch the wire exit and the tool path.',LIT,2.6,bold=1)
    s.path([(0,96),(231,96)])
    s.txt(0,102,'SIDE SUPPORT AXES   /   X 9.75',VIOLET,2.9,bold=1)
    for j,(k,b)in enumerate(g['mounts'].items()):
        y=108+j*5.1
        s.txt(0,y,k,WHITE,2.5,bold=1)
        s.txt(10,y,'Local  '+',  '.join(map(f,b['local'])),LIT,2.5)
        s.txt(48,y,'Tray Y, Z    '+',  '.join(map(f,b['tray'][1:])),WHITE,2.5)
    s.txt(102,102,'CENTERED PLUG TRIAL SUPERSEDED',WHITE,2.9,bold=1)
    s.txt(102,108,'Trial origin (9.75, 11.00, 7.70). Both plug centers are at Z 73.70.',LIT,2.6)
    s.txt(102,113.1,'The deck outlines cross the view at a different X coordinate.',LIT,2.6)
    s.txt(102,118.2,'JR6 sits between decks. JR2, JR3 and JR7 stop short of both.',LIT,2.6)
    s.txt(102,123.3,'No wire, tool, seated depth or physical fit credit.',WHITE,2.6,bold=1)
    return s.result()
