"""Mechanical trials from manufacturer drawings. Run with FreeCAD's command line Python."""
from definition import *
sys.path.insert(0,str(BASE/'geometry'))
from solids import Package,box,post,Part,V,X,Y as VECTOR_Y,Z as UP,joined,bounds
from references import digest
def plain(x,y,z,label):
    return Package(dict(spec=dict(x=x,y=y,z=z,style=label,stand=0,lead=0,pitch=0),pins=[['',0,0]],example={}))
def alpha():
    # At the opening, a 2 mm panel and the 6.5 mm bushing leave 4.5 mm of thread.
    face=381-TOP
    s=plain(24,24,face+15,POT)
    z=face-11.5
    s.put(post(0,0,z,23.4,.53),'steel')
    s.put(post(0,0,z+.53,24,7.23),'aluminum')
    s.put(post(0,0,z+7.76,24,.61),'steel')
    s.put(post(0,0,z+8.37,23.7,1.48),'brown')
    s.put(post(0,0,z+9.85,22.7,1.65),'steel')
    s.put(post(0,0,face,7.2,6.5),'tin')
    for k in range(8):
        s.put(Part.makeTorus(3.79,.20,V(0,0,face+.46+.75*k)),'steel')
    s.put(post(0,0,face+6.5,6,3.8),'aluminum')
    end=post(0,0,face+10.3,5.6,4.7)
    slot=box(0,0,face+10.62,.75,7,5)
    for i in range(18):
        rib=box(2.83,0,face+10.3,.27,.52,4.7)
        rib.rotate(V(),UP,i*20)
        end=end.fuse(rib)
    s.put(end.cut(slot),'tin')
    s.put(box(0,-14.73,z+8.37,11.02,5.75,1.48),'brown')
    for n in (1,2,3):
        angle=(n-2)*25
        a=math.radians(angle)
        x,y=18.5*math.sin(a),-18.5*math.cos(a)
        # The 1.30 mm drill is a study point within the maker's 1.2 to 1.4 range.
        # Body drawing includes R18.8. Keep this unresolved in the check record.
        ear=box(0,-14.88,z+8.37,3.44,5.64,1.48)
        ear.rotate(V(),UP,angle)
        if n!=2:s.put(ear,'brown')
        shoulder=box(0,-16.73,z+9.85,1.5,3.97,.41)
        tail=box(0,-18.5,-2.65,.88,.42,z+12.5)
        rivet=post(0,-14.92,z+10.26,1.74,.49)
        for e in (shoulder,tail,rivet):e.rotate(V(),UP,angle)
        s.put(joined(shoulder,tail,rivet),'tin','pin'+str(n))
    return s
def socket():
    item=plain(WIDTH,DEPTH,LENGTH,SOCKET)
    # Back mounting flips Y in KiCad. Row A is toward smaller cabinet Y.
    body=box(0,0,0,WIDTH,DEPTH,6.35,.12)
    item.put(body,'ink')
    shell=box(0,0,6.35,WIDTH,DEPTH,LENGTH-6.35,.2)
    shell=shell.cut(box(0,0,LENGTH-8.38,WINDOW,2.12,9))
    item.put(shell,'black')
    for k,v in enumerate([ROW_A,ROW_B]):
        sign=-1 if k==0 else 1
        for j,net in enumerate(v):
            if not net:continue
            x=(j-4.5)*2.54
            item.put(box(x,sign*2.54,-2.55,.76,.46,2.55),'tin','pin'+'AB'[k]+str(j+1))
            t=box(x,sign*.94,LENGTH-8.38,1.12,.22,5.55)
            item.put(t,'gold')
    # This asymmetrical blank requires a matching notch in the trial board.
    item.put(box(KEY_OFFSET,0,LENGTH-8.38,.86,2.12,8.38),'orange','trial key')
    return item
def build():
    values={}
    for key,shape in [(POT,alpha()),(SOCKET,socket())]:
        path=PKG/(key+'.step')
        info=shape.export(path)
        info.update(file=path.name,sha256=digest(path))
        values[key]=info
        print(key,info['solids'],info['bounds'],flush=True)
    (DATA/'panel_cases.json').write_text(json.dumps(values,sort_keys=True,separators=(',',':'))+'\n')
if __name__=='__main__':build()
