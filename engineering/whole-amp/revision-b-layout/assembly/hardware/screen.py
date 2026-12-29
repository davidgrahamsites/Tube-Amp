"""TE CGS HSA50 study. Use maximum outer dimensions and nominal hole spacing."""
from forms import *
def schedule(device):
    return [device('HSA','S51 S52 S53 S54','TE CGS HSA501K8J / HSA501K5J','Screen and preamp resistor trial',
            'hsa','HSA',[72.5,30,17],
            'One case study for three 1.8 kΩ resistors and one 1.5 kΩ resistor. The two diagonal holes are 3.3 ±0.2 mm. The fins, terminal eyes and end seals are illustrative. Confirm cooling, terminal insulation and fastener access.',
            basis='Case limit',datum='Heat sink contact face',page=4,upper=[72.5,30,17])]
def hsa(p,s):
    # L, M, N, P and U use drawing maxima. The heat sink is not included.
    base=box(0,0,0,51,13,3.2)
    centers=[(j*19.85,j*10.7,0)for j in (-1,1)]
    feet=[roundxy(j*19.85,j*10,0,11.3,10,3.2,.72)for j in (-1,1)]
    spine=box(0,0,2.9,51,10.4,12.1,.87)
    ribs=[box(0,0,h,51,15.2,1.75,.6)for h in (5,8.7,12.4)]
    top=box(0,0,14.2,51,7.6,2.8,.77)
    case=joined(base,spine,top,*feet,*ribs)
    for x,y,z in centers:
        case=case.cut(post(x,y,-.5,3.3,4.5))
    p.put(case,'anodized','ribbed heat sink housing')
    for j in (-1,1):
        p.put(bar(j*26,0,8.2,8.6,1),'phenolic','end seal')
        p.put(bar(j*28.375,0,8.2,3.2,3.75),'tin','terminal neck')
        eye=roundxy(j*33.25,0,7.67,6,3.4,1.06,.78).cut(post(j*34,0,7,1.85,3))
        p.put(eye,'tin','terminal eye')
    return dict(datums=centers,probe=1.55,projections_mm=[39.7,21.4],ear_mm=3.2)
def check(shape):
    assert bounds(shape)==[-36.25,-15,0,36.25,15,17]
    case=max(shape.Solids,key=lambda k:k.Volume)
    assert bounds(case)==[-25.5,-15,0,25.5,15,17]
    # Recover the bore axes from the two real cylindrical surfaces, through the entire base.
    holes=[]
    for face in case.Faces:
        surface=face.Surface
        if not isinstance(surface,Part.Cylinder)or abs(surface.Radius-1.65)>.0001:continue
        assert abs(surface.Axis.z)>.9999 and abs(face.BoundBox.ZLength-3.2)<.0001
        holes.append([round(surface.Center.x,5),round(surface.Center.y,5)])
    assert sorted(holes)==[[-19.85,-10.7],[19.85,10.7]],holes
    for x,y in holes:
        assert case.common(post(x,y,-.1,3.2999,3.4)).Volume<1e-5
    return dict(centers_mm=sorted(holes),pitch_xy_mm=[39.7,21.4],diameter_mm=3.3,verified=len(holes),
                limits='Nominal bore axes and mounting face only. Check the actual parts before releasing a template.')
