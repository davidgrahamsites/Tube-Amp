"""Separate dimensional comparisons for two 10-inch drivers and the two published Eminence depths."""
from forms import *
from acoustic import section

def schedule(d):
    common='The 256.8 mm frame, 243.8 mm bolt circle and 5.8 mm openings follow the speaker data. Eight positions follow the project trial. Check the actual count and angle. The basket, cone, motor shape, terminals and gasket are illustrative.'
    return [
        d('RC96','driver','Eminence Ragin Cajun · 96.5 mm','Current depth comparison','rc','RC96',[256.8,256.8,96.5],
          'Compare the 8 Ω version with the longer prior sheet. '+common,basis='Published size',datum='Trial depth origin at rim'),
        d('RC109','driver','Eminence Ragin Cajun · 109.2 mm','Earlier depth comparison','rc','RC109',[256.8,256.8,109.2],
          'Use the longer depth for the unresolved size check. '+common,basis='Earlier sheet',datum='Trial depth origin at rim'),
        d('JET','driver','Jensen Tornado Classic 100 · 10 in','Compact cabinet comparison','tornado','JET',[259,259,102.5],
          'The motor projects 95.5 mm behind the rear mounting face. The rim and front gasket add 4.5 and 2.5 mm forward. The eight 8.4 × 6.5 mm slots are on a 245 mm circle. The basket windows, cone and terminals show the general form.',
          basis='Drawing outline',datum='Rear of rim')]

def rim(p,jet):
    # Preserve the real slot direction. The Eminence mounting count remains a comparison input.
    od,bc,z=(259,245,-7)if jet else (256.8,243.8,0)
    face=ring(0,0,z,od,218,7)
    pts=[]
    for a in range(0,360,45):
        x,y=cart(bc/2,a)
        hole=turn(capsule(bc/2,0,z-1,8.4,6.5,9),a)if jet else post(x,y,z-1,5.8,9)
        face=face.cut(hole)
        pts.append([x,y,z+.3])
    p.put(face,'frame'if jet else 'ink','mounting rim')
    return dict(datums=pts,probe=2.7,bolt_circle=bc,holes_assumed=not jet,opening_mm=[8.4,6.5]if jet else [5.8,5.8])

def body(p,s):
    jet=s['style']=='tornado'
    d=rim(p,jet)
    bottom=0 if jet else 7
    end=95.5 if jet else s['nominal'][2]
    plane=end-(35 if jet else 32)
    bottom_r=62 if jet else 67
    height=plane-bottom
    # The two sets of mounting dimensions do not define the cone, vents or terminal block.
    basket=section(113,bottom_r,bottom,height,3.2)
    for a in range(0,360,60 if jet else 90):
        cut=box(88,0,bottom+6,90,67 if jet else 85,height-13)
        rim_edges=[e for e in cut.Edges if e.BoundBox.XLength>89]
        basket=basket.cut(turn(cut.makeFillet(7,rim_edges),a))
    p.put(basket,'frame'if jet else'ink','basket')
    p.put(ring(0,0,bottom-6,218,204,5),'black','surround')
    p.put(section(105,32,bottom-1,height-11,1.7),'graphite','cone')
    p.put(post(0,0,plane-16,58,5),'black','cap')
    if jet:
        p.put(post(0,0,plane,98,5.5),'steel','motor plate')
        motor=post(0,0,plane+5.5,84,29.5)
        edges=[e for e in motor.Edges if e.BoundBox.ZMin>end-.01]
        p.put(motor.makeFillet(3,edges),'enamel','neodymium motor cover')
    else:
        for z,diam,h,finish in [(0,128,7,'steel'),(7,135,17,'graphite'),(24,128,7,'steel'),(31,92,1,'oxide')]:
            p.put(post(0,0,plane+z,diam,h),finish,'motor outline')
    # The small board projects from the motor plate. Do not infer any wire access.
    radius=49 if jet else 64
    circuit=box(0,radius+7,plane,30,18,2.4).cut(post(0,0,plane-.1,2*radius,3))
    p.put(circuit,'phenolic','terminal board')
    for j in (-1,1):
        p.put(box(j*10,radius+11,plane+2.4,5.5,1,7),'red'if j<0 else'tin','tab')
    return dict(**d,projection_mm=end,front_mm=-bottom+7)

def check(shape,key):
    jet=key=='JET'
    length={'JET':95.5,'RC109':109.2,'RC96':96.5}[key]
    lim=bounds(shape);r=129.5 if jet else 128.4
    assert lim==[-r,-r,-7 if jet else 0,r,r,length],lim
    # Probe through the full ring, then confirm that metal borders each opening on both axes.
    plate=max(shape.Solids,key=lambda q:q.BoundBox.XLength)
    z=-7 if jet else 0
    measures=[]
    for a in range(0,360,45):
        x,y=cart(122.5 if jet else 121.9,a)
        assert plate.common(post(x,y,z-.1,5.78,7.2)).Volume<1e-5
        for orientation,extent in [(a,4.2 if jet else 2.9),(a+90,3.25 if jet else 2.9)]:
            for k in (-1,1):
                for off,in_metal in [(-.015,False),(.015,True)]:
                    dx,dy=cart(k*(extent+off),orientation)
                    assert plate.isInside(V(x+dx,y+dy,z+3.5),.00001,False)==in_metal
        measures.append([round(x,5),round(y,5)])
    return dict(verified=8,centers=measures,diameter=2*r,back=length,front=-z,
                limits='Rim size, depth and eight modeled openings. Check count, clock angle and mounting plane on the actual driver.')
