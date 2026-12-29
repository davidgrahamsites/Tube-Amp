"""Unpowered case comparisons for the main voltage selector and the two T1 contactors."""
from forms import *

def schedule(d):
    return [
        d('CA10','selector','Kraus & Naimer CA10 A372-600 E','Voltage selector body study','cam','CA10',[48,48,102.7],
          'The back extends 102.7 mm from the panel. The 48 mm face marks a 2 mm trial panel with the five drawing openings. The grip, guard and conductors are absent. The eight layers show the switch stages. Do not use this model to assign terminals.',
          basis='Drawing outline',datum='Back of panel',page=34,more=['CA10part'],full_handle=False),
        d('LP1K','K1 K2','Schneider LP1K0901BD','T1 contactor study','tesys','LP1K',[45,58,57],
          'One body applies to the two proposed T1 contactors. The family diagram places four screws on a 35 × 50 mm pattern. The 4.4 mm openings illustrate clearance around 4 mm screws. The screw heads and case steps are illustrative. Check the exact plate and wire exits.',
          basis='Drawing outline',datum='Rear mounting face',page=3,more=['LPplate'])]
def cam(p,s):
    # Dimensions in the Australian short form catalog, page 34. No handle depth is given.
    # Preserve the 5-hole panel as a separate solid. Set the rear mounting plane to Z = 0.
    centers=[[x,y,.2]for x in [-18.,18.]for y in [-18.,18.]]
    plate=roundxy(0,0,0,48,48,2,1.6)
    for x,y,_ in centers:plate=plate.cut(post(x,y,-.1,5,2.2))
    p.put(plate.cut(post(0,0,-.1,8,2.2)),'saddle','trial panel')
    # 31.7 mm for one stage. Each additional stage adds 9.5 mm.
    p.put(roundxy(0,0,-3,48,48,3,2),'ink','mounting flange')
    p.put(roundxy(0,0,-22.2,41,41,19.2,2),'graphite','shaft housing')
    for i in range(8):
        z=-22.2-(i+1)*9.5
        core=roundxy(0,0,z+.52,43,43,8.98,2.45)
        p.put(core,'blue'if i%2 else'navy','stage '+str(i+1))
        p.put(roundxy(0,0,z,41.6,41.6,.52,2.3),'ink','separator')
    p.put(roundxy(0,0,-102.7,48,48,4.5,2),'graphite','rear flange')
    return dict(datums=centers+[[0,0,.2]],probe=2.4,pt_plate=2,rear_mm=102.7,stages=8,flange_assumed_mm=48)
def tesys(p,s):
    # The LP1K screw pattern gives centers. It does not give a drill or a wiring plan.
    feet=roundxy(0,0,0,45,58,3,1.1)
    centers=[[x,y,.3]for x in (-17.5,17.5)for y in (-25.,25.)]
    for x,y,_ in centers:feet=feet.cut(post(x,y,-.2,4.4,3.4))
    p.put(feet,'frame','trial foot')
    p.put(roundxy(0,0,3,44.6,43,15,1.6),'ink','rear case')
    p.put(roundxy(0,0,18,44.6,51,11,1.4),'frame','coil housing')
    p.put(roundxy(0,0,29,45,55.5,6,.9),'graphite','terminal carrier')
    for j in (-1,1):
        rack=roundxy(0,j*21.9,35,45,11.7,11.8,.85)
        for i in range(5):
            x=(i-2)*8.5
            rack=rack.cut(post(x,j*21.9,40,6.2,7.2))
            p.put(fastener(x,j*21.9,40,5.1,2),'steel','screw illustration')
        p.put(rack,'frame','terminal block')
    p.put(roundxy(0,0,35,45,31.7,20,.9),'ceramic','front housing')
    p.put(roundxy(0,0,55,44.6,31.4,2,.8),'ink','front bezel')
    return dict(datums=centers,probe=2.,screw_nominal_mm=4.,hole_assumed_mm=4.4)
def check(shape,key):
    camshaft=key=='CA10'
    assert bounds(shape)==([-24,-24,-102.7,24,24,2]if camshaft else[-22.5,-29,0,22.5,29,57])
    slabs=[a for a in shape.Solids if abs(a.BoundBox.ZMin)<.00001]
    assert len(slabs)==1
    circles=[]
    for f in slabs[0].Faces:
        cyl=f.Surface
        if not isinstance(cyl,Part.Cylinder)or cyl.Radius<2:continue
        circles.append([round(cyl.Center.x,4),round(cyl.Center.y,4),round(cyl.Radius*2,4)])
    pitch=[36,36]if camshaft else [35,50]
    goal=[[u*pitch[0]/2,v*pitch[1]/2,5 if camshaft else 4.4]for u in [-1,1]for v in [-1,1]]
    if camshaft:
        goal.append([0,0,8])
        layers=sorted([round(s.BoundBox.ZMin,4)for s in shape.Solids if abs(s.BoundBox.XLength-43)<.0001])
        assert layers==[-97.68,-88.18,-78.68,-69.18,-59.68,-50.18,-40.68,-31.18]
    assert sorted(circles)==sorted(goal),circles
    return dict(verified=len(goal),bores=sorted(circles),pitch=pitch,actual_holes=False,
                limits='Check the trial pattern and the part dimensions separately. No drill template or electrical approval.')
