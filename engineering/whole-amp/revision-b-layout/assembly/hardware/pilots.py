"""Pilot circuit studies. The local zero is the mounting plane, with +Z up."""
from forms import *

def schedule(device):
    return [
        device('F215','A B','Littelfuse 215 · 315 mA','Pilot fuse cartridge trial','f215','F215',[20,5.2,5.2],
               'Cartridge version. Each end cap is 5.1 ±0.6 mm long. Confirm the exact part, holder, clips, extraction space and fuse duty separately. The exposed ceramic diameter is illustrative.',
               basis='Family',datum='Lowest tangent',page=4,upper=[20.5,5.3,5.3]),
        device('IRM','A B','MEAN WELL IRM-10-5','Pilot supply trial','irm','IRM',[45.7,25.4,21.5],
               'Case 222A. Four pins extend 3.5 ±1 mm below the case. The AC pair has a 10.75 mm pitch. The DC pair has an 8 mm pitch. Confirm the installed height, heat clearance and isolation. The case edge profile is illustrative.',
               basis='Drawing outline',datum='Case base',page=3,upper=[46.2,25.9,26.5]),
        device('MGJ','A B','Murata MGJ2D051505SC','Driver supply example','mgj','MGJ',[19.65,10.05,12.65],
               'Study the largest case with the minimum 0.4 mm recess. Five flat pins extend 4.1 ±0.5 mm below the feet. The offsets use the midpoints of two ranges. No location or board holes have been assigned.',
               basis='Case limit',datum='Base of feet',page=9,upper=[19.65,10.05,17.25])]
def irm(p,s):
    # The drawing faces the bottom. Right increases X. Down increases Y.
    p.put(box(0,0,0,*s['nominal'],.63),'graphite','pilot case')
    pins={'AC/L':(3.6,3.45),'AC/N':(3.6,3.45+10.75),'-V':(3.6+38.5,3.45),'+V':(3.6+38.5,3.45+8)}
    for k,(u,v) in pins.items():
        p.put(post(u-22.85,v-12.7,-3.5,1,3.5),'tin','drawing '+k)
    return dict(drawing_origin='Upper left of the bottom view',projection_mm=3.5)
def mgj(p,s):
    x,y,z=s['nominal']
    # Include the published minimum recess under the insulating body.
    # The width of each foot is schematic.
    case=roundxy(0,0,.4,x,y,z-.4,.28)
    ends=[roundxy(side*(x-.72)*.5,0,0,.72,y,.6,.28)for side in (-1,1)]
    p.put(joined(case,*ends),'ink','driver supply')
    for number in (1,2,5,6,7):
        u=(1.62+2.95)*.5+(number-1)*2.54
        v=y-(2.13+2.93)*.5
        p.put(box(u-x*.5,v-y*.5,-4.1,.5,.25,4.5),'tin','drawing '+str(number))
    return dict(drawing_origin='Left edge and nearest long edge, bottom view',projection_mm=4.1)
def check(shape,key):
    # Verify centers and metal section from the reimport, independent of STEP ordering.
    a=key=='IRM'
    case=[q for q in shape.Solids if q.BoundBox.ZMin>=-.0001]
    pins=[q for q in shape.Solids if q.BoundBox.ZMin<-.0001]
    expect={'AC/L':[3.6,3.45],'AC/N':[3.6,14.2],'-V':[42.1,3.45],'+V':[42.1,11.45]} if a else {
        '1':[2.285,2.53],'2':[4.825,2.53],'5':[12.445,2.53],'6':[14.985,2.53],'7':[17.525,2.53]}
    assert len(case)==1 and len(pins)==len(expect)
    b=bounds(case[0])
    assert b==([-22.85,-12.7,0,22.85,12.7,21.5] if a else [-9.825,-5.025,0,9.825,5.025,12.65]),b
    seen={}
    for q in pins:
        m=q.CenterOfMass
        c=[round(m.x-b[0],5),round(m.y-b[1] if a else b[4]-m.y,5)]
        matches=[k for k,v in expect.items()if v==c]
        assert len(matches)==1 and matches[0]not in seen,c
        seen[matches[0]]=c
        bb=q.BoundBox
        assert [round(v,4)for v in (bb.XLength,bb.YLength,bb.ZMin,bb.ZMax)]==([1,1,-3.5,0] if a else [.5,.25,-4.1,.4])
        assert abs(q.Volume-(math.pi*.25*3.5 if a else .5*.25*4.5))<.00001
    assert seen==expect
    if a:
        spacing=[round(seen[v][i]-seen[u][i],5)for u,v,i in [('AC/L','-V',0),('AC/L','AC/N',1),('-V','+V',1)]]
        assert spacing==[38.5,10.75,8]
    else:
        spacing=[round(seen[str(t)][0]-seen['1'][0],5)for t in (2,5,6,7)]
        assert spacing==[2.54,10.16,12.70,15.24]
    return dict(view='Bottom',positions=seen,verified=len(seen),spacing_mm=spacing,
                limits='Reopened nominal lead geometry. No pad, polarity, isolation or service clearance approval.')

def f215(p,s):
    p.put(bar(0,0,2.6,4.65,9.8),'ceramic','ceramic tube')
    for side in (-1,1):
        cap=bar(side*7.45,0,2.6,5.2,5.1)
        rims=[edge for edge in cap.Edges if edge.BoundBox.XLength<.0001]
        p.put(cap.makeFillet(.16,rims),'tin','cartridge cap')
    return dict(cartridge=True,cap_mm=5.1)
def fuse_check(shape):
    assert bounds(shape)==[-10,-2.6,0,10,2.6,5.2]
    caps=sorted((bounds(a)for a in shape.Solids if a.BoundBox.XLength<6))
    assert caps==[[-10,-2.6,0,-4.9,2.6,5.2],[4.9,-2.6,0,10,2.6,5.2]],caps
    return dict(verified=2,limits='Cap length and diameter. No clips or selector dimensions.',end_caps=caps)
