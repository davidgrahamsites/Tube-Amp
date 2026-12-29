"""Draw three scaled views from the KiCad readback. Never infer physical fit from silkscreen."""
from html import escape
from xml.etree import ElementTree
from pathlib import Path
import sys
from trial import V,E,L,BOARD,read,sha
from fitting import OUT,base

class Drawing:
    def __init__(self,title,bounds,width):
        self.x,self.y,x1,y1=bounds
        self.scale=width/(x1-self.x)
        self.width=width
        self.height=round((y1-self.y)*self.scale)
        self.out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {self.height}" role="img" aria-label="{escape(title)}">',
                  f'<title>{escape(title)}</title><rect width="100%" height="100%" fill="#000"/>',
                  '<style>text{font-family:Arial,sans-serif;font-weight:700;stroke:#000;stroke-width:3.5;paint-order:stroke;stroke-linejoin:round}</style>']
    def pos(self,x,y):
        return ((x-self.x)*self.scale,(y-self.y)*self.scale)
    def line(self,a,b,c,w=1,dash='none'):
        x,y=self.pos(*a)
        z,q=self.pos(*b)
        self.out.append(f'<line x1="{x:.2f}" x2="{z:.2f}" y1="{y:.2f}" y2="{q:.2f}" stroke="{c}" stroke-width="{w}" stroke-dasharray="{dash}" stroke-linecap="round"/>')
    def rect(self,b,fill,stroke,w=1,dash='none',radius=0):
        x,y=self.pos(*b[:2])
        z,q=self.pos(*b[2:])
        if z<0 or x>self.width or y>self.height or q<0:return
        self.out.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{z-x:.2f}" height="{q-y:.2f}" rx="{radius*self.scale:.2f}" fill="{fill}" stroke="{stroke}" stroke-width="{w}" stroke-dasharray="{dash}"/>')
    def text(self,x,y,t,c='#ffffff',sz=18,rot=0):
        a,b=self.pos(x,y)
        self.out.append(f'<text transform="translate({a:.2f},{b:.2f}) rotate({rot})" text-anchor="middle" dominant-baseline="central" fill="{c}" font-size="{sz}">{escape(t)}</text>')
    def pad(self,p):
        x,y,z,w=p.geom.bounds
        self.rect((x,y,z,w),'#43291d','#ffc174',1.2,radius=min(z-x,w-y)/2)
        u,v=self.pos(p.x,p.y)
        self.out.append(f'<circle cx="{u:.2f}" cy="{v:.2f}" r="{self.scale*p.drill/2:.2f}" fill="#000"/>')
    def finish(self):
        doc='\n'.join([*self.out,'</svg>'])+'\n'
        ElementTree.fromstring(doc)
        return doc

def center(b):
    return ((b[0]+b[2])/2,(b[1]+b[3])/2)

def plug(d,ref,mount,case,label=True,rot=0,sz=16):
    b=mount['plugs'][ref]['continuous_sweep']
    d.rect(b,'#09212c','#63d7ff',2,'7 4')
    d.rect(case,'none','#518cb0',1.2)
    for p in mount['connector_slots'].get(ref,[]):
        d.rect(p['shape_bounds'],'#000','#9cd8ef',1,radius=.65)
    if label:d.text(*center(b),ref,'#bbecff',sz,rot)

def board_view(pcb,parts,fit):
    d=Drawing("Power board, front to rear. Maximum cases and swept plug footprints.",(-4,-5,230,127),1500)
    refs=['J1108','J1105','JP024','J1111','JP025','J1110','J1107','J1106']
    for k,row in parts.items():
        if not row['body'] or k in refs or k in fit['max_cases']:continue
        b=fit['projected_resistors'].get(k,{}).get('maximum_case',row['body'])
        d.rect(b,'#101921','#627280',1.2)
    plan=list(pcb.edge.exterior.coords)
    for a,b in zip(plan,plan[1:]):d.line(a,b,'#b6bfd1',2)
    for s in fit['isolation']['slots']:d.line(*s['ends'],'#fe8f77',1.30*d.scale)
    for k,shape in fit['max_cases'].items():
        d.rect(shape,'#352013','#ffb06c',2.2)
        x,y=center(shape)
        d.text(x,y-1.8,k,'#ffe2ba',24)
        d.text(x,y+2.2,'58 × 26 mm','#efbe95',16)
    for k in refs:plug(d,k,fit,parts[k]['body'],rot=90 if k=='J1106' else 0,sz=16)
    for p in pcb.pads():
        if p.ref in fit['max_cases']:d.pad(p)
    for k in ['R17','R550','R551','R552','D511','D3','D4','D5','D6','C29','C30']:
        d.text(*center(parts[k]['body'] or parts[k]['yard']),k,'#dbe6ec',14 if k[0]=='R' else 15,90 if k.startswith('R') else 0)
    for ref in ('H4','H6'):
        x,y=fit['tray']['supports'][ref]['center']
        d.rect((x-3.45,y-3.45,x+3.45,y+3.45),'#1b1424','#c692e6',1.6,radius=3.45)
        d.rect((x-1.60,y-1.60,x+1.60,y+1.60),'#000','#c692e6',.7,radius=1.60)
        d.text(x,y,ref,'#f1cdff',13)
    for v in (0,50,100,150,200):
        d.text(v,-2.4,str(v),'#abc6d8',15)
        d.line((v,-1),(v,.15),'#abc6d8')
    d.text(220,-2.4,'X / mm','#abc6d8',14)
    d.text(60,68.5,'10.010 mm minimum with ±0.25 mm center shift','#ffce97',18)
    d.text(177,117,'17 routed cuts   •   1.30 mm wide','#ffad96',20)
    return d.finish()

def slots(pcb,parts,fit):
    d=Drawing("Heater reference slot detail near R512 and R520.",(33.5,89,88.5,119.3),1250)
    for ref,item in fit['projected_resistors'].items():
        b=item['maximum_case']
        if b[0]<33.5 or b[2]>88.5 or not b[1]>90:continue
        d.rect(b,'#222c34','#88a9bf',1.4)
        d.text(*center(b),ref,'#fff',19)
    for p in pcb.pads():
        if 33.5<p.x<88.5 and p.y>89 and p.ref.startswith('R'):d.pad(p)
    for s in fit['isolation']['slots']:
        (x,y),(z,u)=s['ends']
        if x<33.5 or z>88.5:continue
        d.line((x,y),(z,u),'#f39b80',d.scale*1.30)
        d.text((x+z)/2,y,f"CUT {s['number']}",'#fbe7e0',16)
    _,q=fit['isolation']['slots'][4]['ends']
    p,_=fit['isolation']['slots'][5]['ends']
    x=(p[0]+q[0])/2
    d.line((x,92.95),(x,91.4),'#8edaff',2)
    d.line((x,p[1]-.8),(x,95.90),'#8edaff',2)
    d.text(x,90.65,'1.585 mm web','#8edaff',22)
    d.text(60.8,112.825,'5.75 mm air','#b3e2fa',20)
    d.line((57.1,112.825),(50,112.825),'#81c7ea',1.4)
    d.line((50,109.95),(50,115.70),'#81c7ea',1.4)
    for y in [109.95,115.70]:d.line((44.88,y),(50.3,y),'#81c7ea',1.1,'5 3')
    return d.finish()

def plugs(parts,fit):
    d=Drawing("Plug clearances around the JP025 and J1107 board headers.",(111,68,179,108.5),1280)
    for k in ('JP025','J1110','J1107'):
        plug(d,k,fit,parts[k]['body'],sz=20)
    for k in ('R501','R546','R544','R547'):
        shape=fit['projected_resistors'][k]['maximum_case']
        d.rect(shape,'#442b17','#ffbc72',1.4)
        if shape[2]<179:d.text(*center(shape),k,'#ffe2b0',19)
    d.text(150,70.5,'0.520 mm to the fixed header','#d9f6ff',23)
    d.line((161.9,70.5),(174.65,70.5),'#c6eaff',1.5)
    d.line((174.65,70.5),(174.65,89.70),'#c6eaff',1.5)
    d.line((174.65,89.70),(148,89.70),'#c6eaff',1.5)
    d.line((142.1,99.5),(142.1,106.4),'#c6eaff',1.5)
    d.text(142.1,107.2,'0.600 mm between swept plugs','#d9f6ff',21)
    d.text(118.6,79,'12 mm','#e6bb8e',21)
    d.text(118.6,80.7,'trial lip height','#e6bb8e',17)
    return d.finish()

def generate():
    proof=read(E/'assembly.json')
    board=OUT/BOARD
    assert sha(board)==proof['candidate']
    pcb=base.adapter.load_board(board)
    tables=base.adapter.footprints(board.read_text())
    assert proof['isolation']['min_web']==1.585
    assert proof['plug_to_fixed_header'][0]==.52 and proof['plug_pairs'][0][0]==.6
    return {'power.svg':board_view(pcb,tables,proof),'slots.svg':slots(pcb,tables,proof),'plugs.svg':plugs(tables,proof)}

if __name__=='__main__':
    assert sys.argv[1:] in (['--write'],['--check'])
    for label,body in generate().items():
        dst=V/label
        if sys.argv[1]=='--write':dst.write_text(body)
        assert dst.read_text()==body
        print('drawing.py',label,len(body))

