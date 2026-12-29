"""Model the three earlier B1 parts. These comparison shapes never populate the new board."""
from forms import *

def schedule(d):
    return [
      d('LRS50','LRS','MEAN WELL LRS-50-24','Earlier control supply','lrs','lrs50',[99,82,30],
        'B1 comparison only. Case 239A has a 40.5 mm bottom row from the shown wall. The LRS-75-24 trial uses 45.5 mm. Slots, cover, terminal shapes and the internal card are illustrative.',
        page=4,upper=[100,83,31],basis='Earlier drawing',datum='Bottom face',prior=True),
      d('RV10','RV1 RV2 RV3 RV602 RV9 RV4 RV5 RV7 RV6 RV8','Alpha RV24AF-10-15R1','Earlier solder lug control','RV10','alpha15R',[24,30.8,26.7],
        'Smooth shaft. The R1 sheet shows 6.35 mm diameter, 15 mm length and 11.7 mm body depth. The generic drawing differs. Three pierced lugs, locating tab and threads are simplified. The nut and washers show one possible stack on 2 mm metal. Confirm every suffix and knob.',
        page=1,more=['alphaB1'],basis='R1 drawing',datum='Panel shoulder',prior=True),
      d('B3B','J902','B3B-PH-K-S(LF)(SN)','Earlier top entry header','B3B','b3bph',[7.9,4.5,6],
        'J902 comparison only. Top entry. Three 0.5 mm square pins on 2 mm centers. The tails extend 3.4 mm. The slots, pin tips, key and retention features are illustrative. Do not assume a mated height from this model.',
        page=2,more=['jstnow'],basis='Drawing outline',datum='Board surface',prior=True)]

def alpha(p,d):
    # Taiwan Alpha SLH-208-147. The R1 solid shaft differs from the family illustration.
    p.put(spindle(0,0,-11.7,23.92,7.85,.82),'aluminum')
    p.put(post(0,0,-3.85,24,.78),'steel')
    plate=joined(post(0,0,-3.07,23.4,1.4),box(0,-10.1,-3.07,19.94,7.5,1.4))
    for i in (-25,0,25):plate=joined(plate,turn(box(0,-14.5,-3.07,3.7,5.85,1.4),i))
    p.put(plate,'brown')
    p.put(post(0,0,-1.67,22.,1.67),'steel')
    p.put(box(-11.1,0,-1.67,1.2,2.8,4.17,.06).cut(post(0,0,-1.67,22,1.67)),'steel','locating tab')
    # The threads are turned crests. Do not infer screw engagement from their appearance.
    p.put(post(0,0,0,7.2,6.5),'tin')
    for n in range(8):p.put(Part.makeTorus(3.8,.2,V(0,0,.51+n*.75)),'steel')
    shaft=joined(post(0,0,6.5,6.35,8),Part.makeCone(3.175,2.675,.5,V(0,0,14.5)))
    p.put(shaft,'aluminum','smooth shaft')
    for z in (0.,2.4):p.put(ring(0,0,z,14,8.1,.4),'saddle','washer')
    r=11/math.sqrt(3)
    edge=[V(*cart(r,t),2.8)for t in range(0,361,60)]
    nut=Part.Face(Part.makePolygon(edge)).extrude(V(0,0,2))
    p.put(nut.cut(post(0,0,2.7,8.1,2.2)),'tin','hex nut')
    for idx,angle in enumerate([-25,0,25],1):
        eye=roundxy(0,-18.58,-1.8,3.65,.44,1.0,.12)
        lug=joined(box(0,-18.58,-10.1,3.65,.44,8.4,.1),eye)
        cut=joined(Part.makeCylinder(.75,1,V(0,-19,-8.6),Y),Part.makeCylinder(.75,1,V(0,-19,-6),Y),box(0,-18.6,-8.6,1.5,1,2.6))
        strap=box(0,-16.14,-1.67,1.74,4.93,.46)
        stud=post(0,-14.34,-1.21,1.88,.37)
        p.put(turn(joined(lug.cut(cut),strap,stud),angle),'tin','solder lug '+str(idx))
    return {}

def top(p,d):
    # JST PH through-hole drawing. Y=0 is the pin row, 1.7 mm from the front.
    shell=roundxy(0,.55,0,7.9,4.5,6,.08)
    shell=shell.cut(box(0,.55,1.04,7.14,3.75,5.5))
    shell=shell.cut(box(0,-1.55,1.9,3.66,1,4.4))
    for s in (-1,1):
        shell=shell.cut(box(2.95*s,-1.55,2.23,.79,1,2.06))
        shell=shell.cut(joined(bar(3.76*s,0,4.48,1.03,1.1),box(3.76*s,0,4.48,1.1,1.03,2)))
    for x in [-2,0,2]:shell=shell.cut(box(x,0,-.1,.5,.5,1.22))
    p.put(shell,'white','shroud')
    for i,x in enumerate([2,0,-2],1):
        pin=box(x,0,-3.4,.5,.5,8.72)
        p.put(pin,'tin','post '+str(i))
    return {}

def features(shape,key):
    if key=='B3B':
        assert bounds(shape)==[-3.95,-1.7,-3.4,3.95,2.8,6],bounds(shape)
        pins=[bounds(s)for s in shape.Solids if s.BoundBox.ZMin<-2]
        assert len(pins)==3 and sorted(pins)==[[x-.25,-.25,-3.4,x+.25,.25,5.32]for x in (-2,0,2)]
        return dict(post_count=3,pitch_mm=2,tails_mm=3.4,pin_mm=.5)
    assert key=='RV10'
    assert bounds(shape)==[-12,-18.8,-11.7,12,12,15],bounds(shape)
    groups=[bounds(s)for s in shape.Solids]
    assert [-3.175,-3.175,6.5,3.175,3.175,15]in groups
    assert len([v for v in groups if v[0]==-7 and v[3]==7 and v[5]-v[2]<.41])==2
    checks=[]
    for i in (-25,0,25):
        bore=turn(Part.makeCylinder(.6,2,V(0,-19.6,-7.3),Y),i)
        collar=turn(Part.makeCylinder(.22,2,V(1.41,-19.6,-7.3),Y),i)
        def vol(obj):
            return round(sum(s.common(obj).Volume for s in shape.Solids if obj.BoundBox.intersect(s.BoundBox)),6)
        void,metal=vol(bore),vol(collar)
        assert void==0 and metal>.06,(void,metal)
        checks.append([void,metal])
    return dict(lug_and_edge_probe_mm3=checks,shaft_mm=6.35,shaft_interval_mm=[6.25,6.35],reach_mm=[14.5,15.5],
                shoulder_back_mm=11.7,tab_mm=2.5,stack_mm=[.4,2.,.4,2.],bushing_mm=6.5)
METHODS={'B3B':top,'RV10':alpha}
