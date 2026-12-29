"""Photo study for EL34R-47MM. The spring dimensions are a trial around the known socket."""
from forms import *

def schedule(d):
    return [d('CLIP','V5 V6','Mable EL34R-47MM','Retainer shape study','clip','ELclip',[47.6,34.8,102.6],
        'The photos show a ring, two curved fingers and two springs. No drawing confirms a mounting pitch. This study tries the 40 mm socket centers. All clip dimensions are estimates. Small gaps mark the unmodeled hooks. The STEP file contains the clip alone.',
        basis='Photo study',datum='EL34 seat',more=['el34','vtb8'],show_body='V56',display_only=True)]

def finger(deg):
    # The fingers clear the maximum 33.3 mm tube in the unloaded illustration.
    outside=Part.makeCylinder(17.4,5,V(0,0,77),Z,76)
    arc=outside.cut(post(0,0,76,34,7))
    return turn(arc,deg-38)

def coil():
    # Illustrate the stretched shape only. Never infer a spring rate or preload.
    pitch,r,height=2.2,1.32,72.6
    path=Part.makeHelix(pitch,height,r)
    tangent=V(0,2*math.pi*r,pitch)
    wire=Part.Wire([Part.makeCircle(.255,V(r,0,0),tangent)])
    return Part.Wire(path.Edges).makePipeShell([wire],True,True)

def model(p,s):
    # The top rests at the 98 mm crown in the EL34 reference frame.
    crown=ring(0,0,98,34.8,20.8,.6)
    for j in (-1,1):
        crown=joined(crown,box(j*18.65,0,98,4.3,4,.6),box(j*20,0,88.4,1.6,4,10.2))
    p.put(crown,'saddle','cap ring')
    for j in (-1,1):
        # Fingers are curved strips. The straight necks meet the cap at its underside.
        neck=box(0,j*17.14,81,5.4,.43,17)
        p.put(joined(finger(j*90),neck),'saddle','finger')
        tab=roundxy(j*20,0,-4,7.6,6.4,.6,.91).cut(post(j*20,0,-4.2,3.5,1.1))
        # The proposed foot has a raised loop on the outside of the screw.
        web=box(j*23.3,0,-3.4,.75,4.3,7.4)
        top=box(j*21.65,0,4,4.05,4.3,.7)
        p.put(joined(tab,web,top),'saddle','foot')
        spring=coil()
        spring.translate(V(j*20,0,10.2))
        p.put(spring,'strap','spring')
        # Leave the ends separate for inspection. The actual hooks need detail dimensions.
        for z,h in [(4.7,5.22),(83.08,5.32)]:
            end=lead([(j*20,0,z),(j*20,0,z+.53*h),(j*20+1.32,0,z+.7*h),(j*20+1.32,0,z+h)],.55,.48)[0]
            if z>70:
                end.rotate(V(j*20,0,z+h/2),X,180)
            p.put(end,'strap','spring end')
    return dict(datums=[[i*20.,0,-4.]for i in (-1,1)],probe=1.5,
        assumed=dict(installed_pitch=40,hole_diameter=3.5,ear_width=7.6,ear_depth=6.4,seat=-4,ring_od=34.8,ring_id=20.8,
                  finger_id=34,finger_od=34.8,cap_thickness=.6,spring_radius=1.32,wire=.51,pitch=2.2,length=72.6),
        purpose='Schematic gauge only. The name does not confirm any pitch. Do not order or drill from this model.')

def check(shape):
    b=bounds(shape)
    assert b==[-23.8,-17.4,-4,23.8,17.4,98.6],b
    lower=[q for q in shape.Solids if q.BoundBox.ZMin<-.01]
    circles=[]
    for q in lower:
        for f in q.Faces:
            a=f.Surface
            if isinstance(a,Part.Cylinder)and abs(a.Radius-1.75)<1e-5:
                circles.append([round(a.Center.x,5),round(a.Center.y,5)])
    assert sorted(circles)==[[-20,0],[20,0]],circles
    return dict(illustrated=sorted(circles),confirmed_pitch=False,confirmed_fit=False)
