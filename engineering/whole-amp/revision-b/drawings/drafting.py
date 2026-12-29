"""Render an editable KiCad sheet. Keep pin identity, drafting and file export separate."""
from collections import defaultdict
from functools import lru_cache
from itertools import pairwise
from pathlib import Path
from math import sin,cos,radians
import sys
import re

from sources import ROOT,REV
sys.path.insert(0,str(ROOT/'engineering/updated-schematic/tools'))
from kicad_factory import child,children,uid,serialize,resolved,q,parse

# Geometry in 50 mil grid units.
def mm(n):
    return f'{n*1.27:.6f}'.rstrip('0').rstrip('.')


def xy(point):
    return ' '.join(mm(x) for x in point)


def effects(size=1.27,align='',bold=False,hide=False):
    pos=f'(justify {align})' if align else ''
    return f'(effects (font (size {size} {size})'+(' (bold yes)' if bold else '')+') '+pos+(' (hide yes)' if hide else '')+')'


def prop(field,value,x,y,angle=0,size=1.24,align='left',hide=False):
    return f'(property {q(field)} {q(value)} (at {xy((x,y))} {angle}) {effects(size,align,hide=hide)})'


@lru_cache(None)
def library(key):
    package,name=key.split(':')
    if package=='Renegade_B':
        doc=parse((REV/'cad/library/Renegade_B.kicad_sym').read_text())
        symbol,=[s for s in children(doc,'symbol') if s[1]==name]
    else:symbol=resolved(package,name)
    symbol[1]=key
    return symbol


def pin_positions(item,unit,x,y,angle):
    theta=radians(angle)
    for sub in children(item,'symbol'):
        match=re.search(r'_(\d+)_(\d+)$',sub[1])
        if not match or int(match[1]) not in (0,unit) or int(match[2]) not in (0,1): continue
        for pin in children(sub,'pin'):
            num=child(pin,'number')[1]
            px,py,a=map(float,child(pin,'at')[1:4])
            dx,dy=px/1.27,py/1.27
            yield num,(round(x+dx*cos(theta)-dy*sin(theta),6),round(y-dx*sin(theta)-dy*cos(theta),6))


class Page:
    def __init__(self,project,name,title,parts,page,path,document_id):
        self.project=project
        self.name=name
        self.title=title
        self.parts=parts
        self.page=page
        self.path=path
        self.doc=document_id
        self.symbols={}
        self.items=[]
        self.pins={}
        self.at={}
        self.nets=defaultdict(set)
        self.segments=[]
        self.marks=set()
        self.labeled=defaultdict(list)
        self.ids=set()

    def uuid(self,key):
        seed=self.project+'/'+self.name+'/'+str(key)
        assert seed not in self.ids,seed
        self.ids.add(seed)
        return '(uuid '+uid(seed)+')'

    def text(self,x,y,msg,size=1.38,bold=False):
        self.items.append(f'(text {q(msg)} (exclude_from_sim no) (at {xy((x,y))} 0) {effects(size,"left",bold)} {self.uuid("note"+str(len(self.items)))})')

    def component(self,ref,key,x,y,*,angle=0,unit=1,legend=None,lib=None,hide=False,mirror_x=False):
        meta=self.parts[ref]
        if lib is None:lib=library(key)
        self.symbols[key]=lib
        tag=f'{ref}.{unit}'
        pos=dict(pin_positions(lib,unit,x,y,angle))
        if mirror_x:
            assert angle==0
            pos={n:(a,2*y-b) for n,(a,b) in pos.items()}
        assert pos or key=='Mechanical:MountingHole',(ref,key,unit)
        physical='no' if ref.startswith('#') else 'yes'
        dnp='yes' if meta.get('dnp') else 'no'
        onboard='no' if meta.get('external') else physical
        s=(f'(symbol (lib_id {q(key)}) (at {xy((x,y))} {angle}) (unit {unit}) '
           +('(mirror x) ' if mirror_x else '')+f'(in_bom {physical}) (on_board {onboard}) (dnp {dnp}) {self.uuid(tag)}')
        if not legend:
            legend=(x+3,y-1,'left') if angle==0 else (x,y-6,'')
        a,b,align=legend
        if angle in (90,180):
            align={'right':'left','left':'right'}.get(align,align)
        # KiCad property angles are relative to the symbol.
        rot=angle%180
        s+=prop('Reference',ref,a,b,rot,1.32,align,hide)
        s+=prop('Value',meta['value'],a,b+2,rot,1.20,align,hide or meta.get('hide_value',False))
        for k,val in [('Footprint',meta.get('footprint','')),('Datasheet',meta.get('datasheet','')),
                      *meta.get('fields',{}).items()]:
            s+=prop(k,val,x,y,rot,hide=True)
        for n,pt in pos.items():
            idp=f'{ref}.{n}'
            assert idp not in self.pins,idp
            net=meta['pins'][n]
            self.pins[idp]=pt
            assert pt not in self.at,(idp,pt,self.at.get(pt))
            self.at[pt]=idp
            if net:
                self.nets[net].add(pt)
            else:
                self.items.append(f'(no_connect (at {xy(pt)}) {self.uuid("NC"+idp)})')
            s+=f'(pin {q(n)} {self.uuid("pin"+idp)})'
        s+=f'(instances (project {q(self.project)} (path {q(self.path)} (reference {q(ref)}) (unit {unit})))))'
        self.items.append(s)
        return pos

    def part(self,ref,x,y,*,horizontal=False,flip=False,legend=None,unit=1):
        key=self.parts[ref]['device']
        ang=90 if horizontal else 0
        if flip:ang=(ang+180)%360
        return self.component(ref,key,x,y,angle=ang,unit=unit,legend=legend)

    def point(self,node):
        return self.pins[node] if isinstance(node,str) else node

    def net(self,name,*path):
        points=[self.point(z) for z in path]
        for a,b in pairwise(points):
            if a==b:continue
            assert a[0]==b[0] or a[1]==b[1],(name,a,b)
            self.segments.append((name,a,b))
            self.nets[name].update((a,b))

    def label(self,name,pt,side='R'):
        x=self.point(pt)
        self.nets[name].add(x)
        self.labeled[name].append(x)
        align='left' if side in ('R','U') else 'right'
        rot={'R':0,'L':180,'U':90,'D':270}[side]
        self.items.append(f'(global_label {q(name)} (shape passive) (at {xy(x)} {rot}) {effects(1.12,align)} {self.uuid("net"+str(len(self.items)))})')

    def end(self,name,pt,side='R',length=4):
        x,y=self.point(pt)
        delta={'R':(length,0),'L':(-length,0),'U':(0,-length),'D':(0,length)}[side]
        b=(x+delta[0],y+delta[1])
        self.net(name,pt,b)
        self.label(name,b,side)

    def route(self):
        occupied={}
        for name,sites in self.nets.items():
            for site in sites:
                assert occupied.setdefault(site,name)==name,(self.name,name,occupied[site],site)
        # Cut every branch at same-net junctions. Reject wires through unrelated pins or labels.
        edges={}
        for name,a,b in self.segments:
            i=0 if a[0]!=b[0] else 1
            start,stop=sorted((a[i],b[i]))
            nodes=sorted(pt for pt in occupied if pt[1-i]==a[1-i] and start<=pt[i]<=stop)
            for pt in nodes:
                assert occupied[pt]==name,(self.name,name,pt,occupied[pt],a,b)
            for piece in pairwise(nodes):
                assert piece not in edges,(self.name,piece,name)
                edges[piece]=name
        links=defaultdict(set)
        for (a,b),name in edges.items():
            links[a].add(b)
            links[b].add(a)
            self.items.append(f'(wire (pts (xy {xy(a)}) (xy {xy(b)})) (stroke (width 0) (type default)) {self.uuid(str((a,b)))})')
        for site,points in links.items():
            k=len(points)+(site in self.at)
            assert k<=3,(site,k)
            if k==3:
                self.items.append(f'(junction (at {xy(site)}) (diameter 0) (color 0 0 0 0) {self.uuid("tee"+str(site))})')
        for name,sites in self.nets.items():
            todo=list(self.labeled[name])
            found=set()
            while todo:
                a=todo.pop()
                if a in found:continue
                found.add(a)
                todo.extend(links[a]-found)
            assert sites<=found,(self.name,'missing named connection',name,sites-found)
        for n,pt in self.pins.items():
            ref,pin=n.split('.')
            if not self.parts[ref]['pins'][pin]:
                assert pt not in occupied,(n,pt)
        return len(edges)


    def contents(self,paper='A4'):
        frev='REF' if 'Archive' in self.project else 'B'
        drawing='\n'.join(['(kicad_sch (version 20250114) (generator "renegade_drawings")',
             f'(uuid {self.doc}) (paper {q(paper)})',
             f'(title_block (title {q(self.title)}) (date "2026-12-25") (rev {q(frev)})',
             f'(company "Renegade  /  Electric") (comment 1 "Study only. Do not build or power."))',
             '(lib_symbols',*[serialize(sym) for sym in self.symbols.values()],')',*self.items,
             ('(sheet_instances (path "/" (page "1")))' if self.page==1 else ''),')',''])

        bare=re.sub(r'"(?:\\.|[^"\\])*"','',drawing)
        assert bare.count('(')==bare.count(')'),self.name
        return drawing

    def pin(self,name,ref,n,direction='R',length=4):
        assert name==self.parts[ref]['pins'][str(n)],(name,ref,n)
        self.end(name,ref+'.'+str(n),direction,length)

    def node(self,name,x,y,side='R'):
        self.label(name,(x,y),side)

    def rail(self,name,point,up=False,length=5,left=False):
        x,y=self.point(point)
        new=x,y+(-length if up else length)
        self.net(name,point,new)
        self.label(name,new,'L' if left else 'R')

    def flag(self,name,tag,x,y):
        ref='#FLG'+str(tag).zfill(3)
        self.parts[ref]=dict(value='PWR_FLAG',pins={'1':name})
        self.component(ref,'power:PWR_FLAG',x,y,hide=True)


def build(folder,project,title,parts,chapters,notes,*,title_sheet=None,descriptions=None):
    folder.mkdir(exist_ok=True,parents=True)
    primary=uid(project+'/root')
    cover=Page(project,project,title,parts,1,'/'+primary,primary)
    if title_sheet is None:
        cover.text(16,19,'RENEGADE    /    ELECTRIC GUITAR AMPLIFIER',1.68,True)
        cover.text(16,27,title,2.6,True)
        for i,line in enumerate(notes):
            cover.text(16,36+i*4,line,1.44)
    else:
        title_sheet(cover)
    issued=[]
    pins=set()
    width=95
    wide=len(chapters)>9
    cols=3 if wide else 2
    assert len(chapters)<=24
    for i,(file,heading,draw) in enumerate(chapters):
        num=i+2
        doc=uid(project+'/'+file+'/file')
        name=uid(project+'/'+file+'/sheet')
        s=Page(project,file,heading,parts,num,'/'+primary+'/'+name,doc)
        s.text(14,15,f'{num:02d}     /     '+heading,2.01,True)
        draw(s)
        count=s.route()
        assert pins.isdisjoint(s.pins.keys()),pins & s.pins.keys()
        pins.update(s.pins.keys())
        target=folder/(file+'.kicad_sch')
        target.write_text(s.contents())
        issued.append(dict(page=num,file=target.name,heading=heading,wires=count,pins=len(s.pins)))
        x=16+i%cols*103 if wide else 16+i%2*107
        y=56+i//cols*(18 if len(chapters)>21 else 19)
        if descriptions:cover.text(x+3,y+5,descriptions[i],1.37)
        cover.items.append(f'(sheet (at {xy((x,y))}) (size {xy((width,10))}) '
            f'(stroke (width 0.254) (type default)) (fill (color 0 0 0 0)) (uuid {name}) '
            +prop('Sheetname',f'{num:02d}    {heading}',x,y-1.8,0,1.43)
            +prop('Sheetfile',target.name,x,y+12,0,1.02)
            +f'(instances (project {q(project)} (path {q("/"+primary)} (page {q(num)})))))')
    expected={r+'.'+n for r,p in parts.items() for n in p['pins']}
    assert expected==pins,(expected-pins,pins-expected)
    path=folder/(project+'.kicad_sch')
    path.write_text(cover.contents('A3' if wide else 'A4'))
    return path,issued
