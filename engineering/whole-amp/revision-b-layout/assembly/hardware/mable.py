"""Illustrate the received transformer separately from the cabinet space reservation."""
from forms import *
import math

# Only the core uses a dimension table. The label suggests a 35 mm stack.
# The flanges and lug positions show the form in the owner's two pictures.
# Do not add a mounting hole pattern from a photograph.
CORE=76.2,35.,63.5
WINDOW=12.7,38.1
BAR=25.4
BOTTOM=1.6
SHEET=1.15
SIDES=[(-1,['P1','SG1','B+','SG2','P2'],6.1),(1,['0','4','8'],9.1)]
def axis(x,y,z,diameter,length):
    return Part.makeCylinder(diameter/2,length,V(x,y,z),Y)
def build_core(p):
    w,d,h=CORE
    core=box(0,0,BOTTOM,w,1,h)
    for i in (-1,1):
        core=core.cut(box(i*(BAR+WINDOW[0])/2,0,BOTTOM+12.7,WINDOW[0],d+2,WINDOW[1]))
    for x in (-31.75,31.75):
        for z in (BOTTOM+6.35,BOTTOM+57.15):
            core=core.cut(axis(x,-20,z,5,40))
            p.put(axis(x,-18.65,z,3.95,37.3),'steel','tie rod')
            for sign in (-1,1):
                washer=ring(0,0,0,8.5,4.4,.72)
                bolt=fastener(0,0,.72,6.8,2.34)
                for form,finish in [(washer,'saddle'),(bolt,'steel')]:
                    form.rotate(V(),X,-90*sign)
                    form.translate(V(x,sign*18.65,z))
                    p.put(form,finish,'fastener')
    # Subdivide the reference core for display without extending its boundaries.
    # These color bands do not establish the gauge of the plates.
    for i in range(35):
        section=core.copy()
        section.translate(V(0,i-17,0))
        p.put(section,'graphite' if i%2 else 'frame','reference core')
def bracket(p,side):
    # The rails have blank feet. The slot length and pitch are unknown.
    a=side
    frame=box(0,a*(17.5+SHEET/2),SHEET,76.2,SHEET,66.6-2*SHEET)
    frame=frame.cut(box(0,a*18,3.5,51.6,4,59.6))
    for x in [-31.75,31.75]:
        for z in [BOTTOM+6.35,BOTTOM+57.15]:
            frame=frame.cut(axis(x,a*18-3,z,5,6))
    for base in (0,66.6-SHEET):
        foot=roundxy(0,a*24.25,base,76.2,13.5,SHEET,.9)
        notch=roundxy(0,a*31.7,base-.2,34,8.4,SHEET+.4,2.22)
        foot=foot.cut(notch)
        frame=frame.fuse(foot)
    p.put(frame.removeSplitter(),'copper','blank bracket')
def bobbin(p):
    # Keep the center leg and two outer legs distinct. Show one outer layer of tape.
    def sleeve(width,depth,z,t,r):
        return roundxy(0,0,z,width,depth,t,r).cut(box(0,0,z-.1,26,35.6,t+.2))
    for z in (14.7,50.55):
        p.put(sleeve(49.9,59.2,z,1.5,4),'ceramic','flange')
    p.put(sleeve(46.7,56.8,16.2,34.35,8.15),'ink','winding wrap')
    label=roundxy(0,0,18.6,46.89,56.99,29.45,8.245)
    p.put(label.cut(roundxy(0,0,18.5,46.7,56.8,29.7,8.15)),'oxide','identification band')
    for side,names,pitch in SIDES:
        y=side*25.95
        # The facing side is read left to right. A remote side reverses local X.
        for i,tag in enumerate(names):
            x=-side*(i-(len(names)-1)/2)*pitch
            lug=box(x,y,6.9,3.15,1,7.8,.37)
            lug=lug.cut(axis(x,y-1,9,1.75,2))
            p.put(lug,'tin','tab '+tag)
        # Short insulating fins between tabs, separate from the solder surfaces.
        for i in range(len(names)-1):
            x=(i-(len(names)-2)/2)*pitch
            p.put(box(x,y,12.46,1.36,5.45,2.24,.23),'ceramic','divider')
def study(p,d):
    build_core(p)
    bracket(p,-1);bracket(p,1)
    bobbin(p)
    return dict(display_only=True,frame_holes=False,core_reference_mm=list(CORE),window_mm=list(WINDOW),
       assumed=dict(sheet_mm=SHEET,foot_depth_mm=13.5,primary_pitch_mm=6.1,secondary_pitch_mm=9.1,stack_mm=35),
       terminals=[labels for side,labels,pitch in SIDES])
def check(shape):
    # Use only geometric features in the reopened file. Check the two opposed lug rows.
    slots={}
    for side,names,pitch in SIDES:
        parts=sorted([s for s in shape.Solids if abs(s.BoundBox.ZMin-6.9)<.001 and abs(s.BoundBox.ZMax-14.7)<.001
                    and s.CenterOfMass.y*side>0],key=lambda s:-side*s.CenterOfMass.x)
        assert len(parts)==len(names)
        for i,item in enumerate(parts):
            x=-side*(i-(len(names)-1)/2)*pitch
            assert abs(item.CenterOfMass.x-x)<.001
            bore=axis(x,25.95*side-1,9,1.6,2)
            assert bore.common(item).Volume<.0001
            slots[names[i]]=list(bounds(item))
    corebands=[s for s in shape.Solids if abs(s.BoundBox.YLength-1)<.0001 and abs(s.BoundBox.XLength-76.2)<.0001]
    assert len(corebands)==35
    assert all(abs(s.BoundBox.ZLength-63.5)<.0001 for s in corebands)
    assert len(slots)==8 and len(shape.Solids)>40
    assert bounds(shape)==[-38.1,-31.0,0,38.1,31.0,66.6]
    return dict(lugs=slots,verified=8,physical=False,drilling=False)
