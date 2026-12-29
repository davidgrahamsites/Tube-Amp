"""Draw plan views from reviewed copper. A dot marks a pin. Never invent missing copper."""
from html import escape
from pathlib import Path
import json
import sys
from loops import network,path,OUT,WHOLE

HOT='#ff995c'
COLD='#4adbef'
SHARED='#ff77bc'
VIOLET='#bca1ff'
PAPER='#ffffff'
FAINT='#93a7bf'
BLUE='#86b4ff'
STROKE='stroke-linecap="round" stroke-linejoin="round"'


class View:
    def __init__(self,name,board,title,crop):
        self.b=board
        self.name=name
        self.g=network(board)
        x,y,w,h=crop
        self.scale=1000/w
        self.x=48-x*self.scale
        self.y=98-y*self.scale
        self.bottom=98+h*self.scale
        self.a=[]
        self.title=title
        self.pins={}
        for ref,f in board['features'].items():
            for pad in f['pads']:
                self.pins[ref+'.'+pad['n']]=pad['xy']
        self.label(48,43,title,PAPER,29)
        self.label(48,74,name+'   /   COMPONENT SIDE     ·     BOTH COPPER LAYERS     ·     FROZEN DRAFT',FAINT,16)
        self.a.append(f'<defs><clipPath id="board"><rect x="48" y="98" width="1000" height="{h*self.scale:.2f}"/></clipPath></defs>')
        self.a.append('<g clip-path="url(#board)">')
        if name=='Main':
            boundary=json.loads((WHOLE/'three-board-layout/chassis.json').read_text())['main_outline_xy']
            self.line(boundary+[boundary[0]],'#648099',1.8)
        else:
            size=board['extent_mm'][1]
            self.rect(0,0,round(size[0]),round(size[1]),'none','#648099')
        for t in board['tracks']:
            if t['kind']=='via':
                self.dot(t['start'],1.6,'#526880')
            else:
                self.line([t['start'],t['end']],'#2a3541' if t['layer']=='F.Cu' else '#202c36',max(1,min(4,t['width']*self.scale*.84)))
        for f in board['features'].values():
            for p in f['pads']:
                self.dot(p['xy'],max(2,min(p['size'])*self.scale*.33),'#394755')
                if p['drill'][0]>0:
                    self.dot(p['xy'],max(1,p['drill'][0]*self.scale*.36),'#000')

    def xy(self,point):
        return self.x+point[0]*self.scale,self.y+point[1]*self.scale

    def label(self,x,y,t,color=PAPER,size=21,anchor='start'):
        self.a.append(f'<text x="{x:.1f}" y="{y:.1f}" fill="{color}" font-size="{size}" font-weight="600" text-anchor="{anchor}" stroke="#000" stroke-width="4" paint-order="stroke">{escape(t)}</text>')

    def rect(self,x,y,w,h,fill,stroke):
        u,v=self.xy((x,y))
        self.a.append(f'<rect x="{u:.2f}" y="{v:.2f}" width="{w*self.scale:.2f}" height="{h*self.scale:.2f}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')

    def line(self,points,color,width):
        coords=' '.join('%.2f,%.2f'%self.xy(p) for p in points)
        self.a.append(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="{width}" {STROKE}/>')

    def dot(self,pt,r,fill,stroke='none',dash=False):
        x,y=self.xy(pt)
        dash='stroke-dasharray="7 6"' if dash else ''
        self.a.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{fill}" stroke="{stroke}" stroke-width="2.3" {dash}/>')

    def route(self,ids,color,width=5):
        src,dst=ids.split()
        length,nodes=path(self.g,src,dst)
        assert length is not None,ids
        coords=[(n[1]/1e6,n[2]/1e6) for n in nodes if n[0]!='pin']
        self.line(coords,color,width)
        for p in (coords[0],coords[-1]):
            self.dot(p,width+1,'#000',color)

    def tag(self,pin,label,dx,dy,color):
        p=self.pins[pin]
        x,y=self.xy(p)
        self.dot(p,6,'#000',color)
        self.label(x+dx,y+dy,label,color,20,'end' if dx<0 else 'start')

    def write(self,file,legend):
        self.a.append('</g>')
        for i,(color,caption) in enumerate(legend):
            y=self.bottom+38+32*i
            self.a.append(f'<path d="M49 {y-7}h31" stroke="{color}" stroke-width="5"/>')
            self.label(92,y,caption,color,21)
        height=int(self.bottom+44+32*len(legend))
        root=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1096 {height}" width="1096" height="{height}" font-family="Arial, sans-serif"><title>{escape(self.title)}</title><rect width="100%" height="100%" fill="#000"/>'
        (OUT/(file+'.svg')).write_text(root+'\n'+'\n'.join(self.a)+'\n</svg>\n')


def reverb(board):
    v=View('Reverb',board,'The tank drive and pickup share a return path',(-2,-2,104,76))
    v.route('JR2.2 C610.2',HOT,5.3)
    v.route('JR3.2 R607.2',SHARED,7)
    for r in ('JR3.1 C604.1','C604.2 U11.3'):
        v.route(r,COLD)
    for r in ('U10.7 R605.1','R605.2 C603.1','C603.2 JR2.1'):
        v.route(r,BLUE,3.4)
    v.tag('JR2.2','JR2',-11,7,HOT)
    v.tag('C610.2','C610',-12,5,HOT)
    v.tag('JR3.2','JR3',13,24,SHARED)
    v.tag('R607.2','R607',12,24,SHARED)
    v.tag('U11.3','U11',-13,5,COLD)
    v.tag('U10.7','U10',-15,2,BLUE)
    v.write('pickup',[(BLUE,'Tank drive from U10 through R605 and C603 to JR2'),
        (HOT,'Return from JR2 pin 2 to C610 pin 2     •     223.470 mm including the pink section'),
        (SHARED,'Shared pickup reference from JR3 pin 2 to R607 pin 2     •     66.281 mm'),
        (COLD,'Pickup from JR3 through C604 to U11 pin 3')])
    v=View('Reverb',board,'Follow both sides of the relay coil',(-1,-2,103,76))
    v.route('JR6.4 K3.1',HOT)
    v.route('JR6.5 K3.16',COLD)
    for p in ('K3.1 D341.1','K3.16 D341.2'):
        v.route(p,SHARED)
    for p in ('JR3.1 C604.1','C604.2 U11.3','JR3.2 R607.2'):
        v.route(p,VIOLET,3.6)
    v.tag('JR6.4','JR6',11,-10,HOT)
    v.tag('K3.1','K3',11,19,HOT)
    v.tag('D341.2','D341',-12,4,SHARED)
    v.tag('JR3.2','JR3',12,24,VIOLET)
    v.write('relay',[(HOT,'Coil supply from JR6 pin 4 to K3 pin 1     •     35.628 mm'),
       (COLD,'Switched lead from K3 pin 16 to JR6 pin 5     •     78.356 mm'),
       (SHARED,'Older D341 release path     •     The second path continues to D342 on PowerControl.'),
       (VIOLET,'Tank pickup and reference     •     Inspect the external leads and the tank coil too.')])


def power(board):
    v=View('PowerControl',board,'The relay driver shares the reset reference',(95,-3,156,99))
    for r in ('JC021.4 D201.1','D201.2 JC021.3'):
        v.route(r,HOT,4.2)
    for r in ('JC021.5 D204.3','D204.2 JC021.2'):
        v.route(r,COLD,4.2)
    v.route('Q2.2 JC022.1',VIOLET,6)
    v.route('U3.2 JC022.1',SHARED,3.7)
    v.tag('Q2.2','Q2',10,-9,VIOLET)
    v.tag('U3.2','U3',-11,-6,SHARED)
    v.tag('JC022.1','JC022',-15,-10,SHARED)
    v.tag('JC021.4','JC021',-11,-10,HOT)
    v.tag('D201.2','D201',10,-9,HOT)
    v.tag('D204.2','D204',-8,-17,COLD)
    v.write('supply',[(HOT,'One charging interval     •     JC021 pin 4 through D201 to pin 3'),
        (COLD,'Opposite branch     •     JC021 pin 5 through D204 to pin 2'),
        (VIOLET,'Relay driver reference from Q2 pin 2 to JC022 pin 1'),
        (SHARED,'Reset reference from U3 pin 2 to JC022 pin 1     •     Check the shared lower path.')])
    fit=json.loads((OUT/'fit.json').read_text())
    v=View('PowerControl',board,'Check the chuck at all six mounting holes',(-23,-22,294,137))
    for ref,(a,b,c,d) in fit['case_xyxy_mm'].items():
        v.rect(a,b,c-a,d-b,'#133445',COLD)
        x,y=v.xy(((a+c)/2,(b+d)/2))
        v.label(x,y+6,ref,COLD,22,'middle')
    for ref,q in fit['holes'].items():
        p=q['axis_mm']
        color=SHARED if q['below_radius'] else HOT if q['below_trial_allowance'] else FAINT
        v.dot(p,23.25*v.scale,'none',color)
        v.dot(p,25.25*v.scale,'none',color,True)
        x,y=v.xy(p)
        v.label(x,y+6,ref,color,22,'middle')
    v.write('access',[(COLD,'Maximum film capacitor outlines     •     58 × 26 mm on the board'),
        (SHARED,'H1, H4 and H5     •     Solid circle shows the 46.5 mm chuck.'),
        (HOT,'H6     •     Dashed circle adds the proposed 2 mm radial allowance.'),
        (FAINT,'H2 and H3 clear these four capacitors only. The motor and other parts need checks.')])


def main_board(board):
    v=View('Main',board,'The feedback path stops at the two marked pads',(-2,-2,162,125))
    v.route('JM008.1 R2.1',COLD)
    v.route('JM023.1 R10.1',HOT)
    for r in ('JM902.5 R908.1','R908.2 U901.3','JM902.4 R909.1'):
        v.route(r,VIOLET,3.7)
    v.tag('JM008.1','JM008',10,20,COLD)
    v.tag('R2.1','R2',-10,-4,COLD)
    v.tag('JM023.1','JM023',-12,-4,HOT)
    v.tag('R10.1','R10',10,-2,HOT)
    v.tag('JM037.1','JM037',10,23,SHARED)
    v.tag('R31.1','R31',11,23,SHARED)
    v.tag('JM902.5','JM902',-11,-15,VIOLET)
    v.tag('U901.3','U901',15,9,VIOLET)
    v.write('main',[(SHARED,'Open feedback connection from JM037 to R31     •     No copper joins these pads.'),
       (COLD,'Clean input fragment from JM008 to R2'),(HOT,'Drive input fragment from JM023 to R10'),
       (VIOLET,'Return from JM902 through R908 to U901 and the reference route to R909')])


if __name__=='__main__':
    data=json.loads(Path(sys.argv[1]).read_text())
    reverb(data['Reverb'])
    power(data['PowerControl'])
    main_board(data['Main'])
