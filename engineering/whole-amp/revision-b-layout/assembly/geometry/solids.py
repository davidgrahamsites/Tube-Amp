"""Build colored STEP solids in a right-handed component frame. Dimensions in mm."""
import math,re
import FreeCAD as App, Part
V=App.Vector
Z=V(0,0,1)
X=V(1,0,0)
Y=V(0,1,0)
# Display finishes only. Never use case color to identify a value.
PALETTE=dict(tin='b1bbc6',steel='81929f',aluminum='d2d9dc',graphite='32353c',black='191f2b',
             brown='744330',ink='14191c',ceramic='f1e7d9',white='f3f6f6',blue='3477ac',
             oxide='4d858b',metal='5aa8c5',hvr='a34046',cement='acc3c9',gold='cf9a48',
             zener='b94e1e',rectifier='272731',tubular='efc352',film='ac3434',poly='33597d',
             tdk='286c9c',pet='798793',wima='cc4041',link='3d4955',can='233249',
             orange='e5773f',navy='182a46',red='d7514a',cotton='ebebe4',teal='187785')
def box(x,y,z,w,d,h,r=0):
    b=Part.makeBox(w,d,h,V(x-w/2,y-d/2,z))
    if r:
        radius=min(r,min(w,d,h)*.43)
        b=b.makeFillet(radius,b.Edges)
    return b
def post(x,y,z,d,h):
    return Part.makeCylinder(d/2,h,V(x,y,z))
def bar(x,y,z,d,l):
    return Part.makeCylinder(d/2,l,V(x-l*.5,y,z),X)
def rectangle(a,b,width,thickness,normal=X):
    """Sweep a rectangular cross section along a straight run."""
    a,b=V(*a),V(*b)
    u=normal*(width*.5)
    v=normal.cross(b-a).normalize()*(thickness*.5)
    return Part.Face(Part.makePolygon([a-u-v,a+u-v,a+u+v,a-u+v,a-u-v])).extrude(b-a)
def lead(points,d,r):
    """Use a tangent arc at each change in direction. Keep both straight ends."""
    p=[V(*t)for t in points]
    edges=[]
    here=p[0]
    for a,b,c in zip(p,p[1:],p[2:]):
        u=(b-a).normalize()
        v=(c-b).normalize()
        theta=u.getAngle(v)
        if theta<1e-6:continue
        radius=min(r,.465*min((b-a).Length,(c-b).Length)/math.tan(theta/2))
        assert radius>d*.5,(points,d,r,radius)
        q=radius*math.tan(theta/2)
        start=b-u*q
        end=b+v*q
        mid=b+(v-u).normalize()*(radius*(1/math.cos(theta/2)-1))
        edges.extend((Part.makeLine(here,start),Part.Arc(start,mid,end).toShape()))
        here=end
    edges.append(Part.makeLine(here,p[-1]))
    path=Part.Wire(edges)
    profile=Part.Wire([Part.makeCircle(d/2,p[0],p[1]-p[0])])
    return path.makePipeShell([profile],True,True),path.Length
def joined(*parts):
    return parts[0].multiFuse(list(parts[1:])).removeSplitter()
def colors(raw,labels):
    """Style the manifold solids in the AP214 file. Keep original face geometry."""
    ents=re.findall(r'#(\d+) = (?:MANIFOLD_SOLID_BREP|BREP_WITH_VOIDS)\(',raw)
    assert len(ents)==len(labels),(len(ents),len(labels))
    ctx=re.search(r'#(\d+) = \( GEOMETRIC_REPRESENTATION_CONTEXT',raw)[1]
    i=max(map(int,re.findall(r'#(\d+) =',raw)))
    lines=[]
    def add(value):
        nonlocal i
        i+=1
        lines.append(f'#{i} = {value};')
        return f'#{i}'
    styles={}
    tags=[]
    for ent,(paint,_)in zip(ents,labels):
        if paint not in styles:
            color=PALETTE[paint]
            rgb=','.join(f'{int(color[n:n+2],16)/255:.6f}'for n in (0,2,4))
            a=add(f"COLOUR_RGB('{paint}',{rgb})")
            a=add(f"FILL_AREA_STYLE_COLOUR('',{a})")
            a=add(f"FILL_AREA_STYLE('',({a}))")
            a=add(f"SURFACE_STYLE_FILL_AREA({a})")
            a=add(f"SURFACE_SIDE_STYLE('',({a}))")
            a=add(f"SURFACE_STYLE_USAGE(.BOTH.,{a})")
            styles[paint]=add(f'PRESENTATION_STYLE_ASSIGNMENT(({a}))')
        tags.append(add(f"STYLED_ITEM('color',({styles[paint]}),#{ent})"))
    add(f"MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',({','.join(tags)}),#{ctx})")
    return raw.replace('ENDSEC;\nEND-ISO-10303-21;', '\n'.join(lines)+'\nENDSEC;\nEND-ISO-10303-21;')
def bounds(shape):
    a=shape.optimalBoundingBox(False,False)
    return [round(x,5)for x in [a.XMin,a.YMin,a.ZMin,a.XMax,a.YMax,a.ZMax]]
class Package:
    def __init__(self,row):
        self.shapes=[]
        self.labels=[]
        self.pins=row['pins']
        self.spec=row['spec']
        self.sample=row['example']
        self.form=[]
        self.x,self.y,self.z=(self.spec[k]for k in ('x','y','z'))
        self.style=self.spec['style']
        self.stand,self.d,self.pitch=(self.spec[k]for k in ('stand','lead','pitch'))
        self.cx=(min(p[1]for p in self.pins)+max(p[1]for p in self.pins))/2
        self.cy=(min(p[2]for p in self.pins)+max(p[2]for p in self.pins))/2
    def put(self,shape,paint='tin',role='body'):
        assert paint in PALETTE,paint
        assert shape.Solids and shape.isValid(),(self.style,role,paint)
        for s in shape.Solids:
            assert s.Volume>0 and s.isClosed(),(self.style,paint,s.Volume)
            self.shapes.append(s)
            self.labels.append((paint,role))
    def wire(self,pin,points,radius):
        metal,span=lead(points,self.d,radius)
        self.form.append([pin,round(span,4)])
        self.put(metal,'tin','pin'+pin)
    def export(self,path):
        obj=Part.makeCompound(self.shapes)
        obj.exportStep(str(path))
        text=colors(path.read_text(),self.labels)
        text=re.sub(r"(FILE_NAME\(')[^']+','[^']+'",r"\g<1>"+path.stem+"','2026-12-28T00:00:00'",text)
        assert 'STYLED_ITEM' in text
        path.write_text(text)
        sh=Part.read(str(path))
        assert len(sh.Solids)==len(self.shapes) and sh.isValid() and all(s.isClosed() for s in sh.Solids)
        assert abs(obj.Volume-sh.Volume)<1e-5*max(1,obj.Volume)
        assert max(abs(a-b)for a,b in zip(bounds(sh),bounds(obj)))<.001
        return dict(solids=len(self.shapes),bounds=bounds(sh),volume_mm3=round(sh.Volume,5),colors=self.labels,wire_mm=self.form)
