"""Study the supply housing and off-board power parts. No internal circuit is implied."""
from forms import *

def supply(p,d):
    # Case 239A or 240A. The long side shown below the plan is the negative Y wall.
    wide=d['key']=='LRS'
    length,width,height=d['nominal']
    assert [length,width,height]==[99,97 if wide else 82,30]
    half=width/2
    y0=(45.5 if wide else 40.5)-half
    base=box(0,0,0,length,width,1)
    axes=[[-29,y0,0],[26,y0,0]]
    for x,y,z in axes:base=base.cut(post(x,y,-1,3,4))
    p.put(base,'alloy')
    for sign in (-1,1):
        y=(half-.5)*sign
        wall=box(0,y,1,length,1,28)
        if sign==-1:
            for x in [-39.5,34.5]:wall=wall.cut(Part.makeCylinder(1.5,4,V(x,y-2,15),Y))
            for i in range(3):
                wall=wall.cut(box(3.5+6*i,y,9,3,2,15,.78))
        p.put(wall,'saddle')
    p.put(box(49,0,1,1,width-2,28),'saddle')
    # Vents, internal card and five terminals describe the appearance only.
    lid=roundxy(7,0,29,85,width,1,1.5)
    n=4 if wide else 3
    for i in range(-4,5):
        for j in range(-n,n+1):
            lid=lid.cut(post(7+i*8.5,10*j+2.4*(i%2)-1,28,6.35,3))
    p.put(lid,'aluminum')
    p.put(box(6,0,6,80,width-5,1.6,.3),'oxide')
    t=half-16.5
    p.put(box(-41.6,t-19,5.8,14,49,7.3,.5),'ink')
    for i in range(6):
        p.put(box(-41.6,t+4.75-9.5*i,13.1,14,.9,8,.15),'ink')
    for i in range(5):
        y=t-9.5*i
        p.put(box(-42,y,13.1,10.1,7.3,.7,.15),'tin')
        p.put(fastener(-42,y,13.8,6.6,2.1),'steel','terminal '+str(i+1))
    p.put(post(-41,-half+15,8,4.6,6.3),'teal')
    p.put(fastener(-41,-half+6,8,7.7,5.8),'blue')
    return dict(datums=axes,probe=1.3)

def check_supply(shape,key):
    # Test the finished solids, including wall material on the opposite side.
    half,row,callout={'LRS':(48.5,45.5,5),'LRS50':(41,40.5,3)}[key]
    assert bounds(shape)==[-49.5,-half,0,49.5,half,30]
    def volume(probe):
        return round(sum(s.common(probe).Volume for s in shape.Solids if probe.BoundBox.intersect(s.BoundBox)),6)
    def side(y):return [volume(Part.makeCylinder(1.3,2,V(x,y,15),Y))for x in (-39.5,34.5)]
    yz=side(-half-.5);back=side(half-1.5)
    assert yz==[0,0] and min(back)>5
    # Confirm solid material around each datum and solid material at the other row.
    block=[]
    for x in (-29,26):
        assert volume(post(x,row-half,-.1,2.6,1.3))==0
        for i in [0,90,180,270]:
            dx,dy=cart(1.75,i)
            assert volume(post(x+dx,row-half+dy,-.1,.3,1.3))>.065
        block.append(volume(post(x,86-row-half,-.1,2.6,1.3)))
    assert min(block)>5
    return dict(bottom_from_wall_mm=row,case_mm=[99,half*2,30],case_no='240A'if key=='LRS'else '239A',
                bottom_note_mm=callout,bottom_centers_mm=[20.5,75.5],side_centers_mm=[10,84],side_height_mm=15,
                side_probe_mm3=yz,far_wall_control_mm3=back,alternate_row_control_mm3=block,
                scope='The drawing labels the bottom pair M3 and gives L. No screw length is selected. Side checks apply only to the wall shown in the drawing.')

def can(p,d):
    screw=d['style']=='stud'
    dia=51 if screw else 35
    h=82 if screw else 45
    edge=5.5 if screw else 4.1
    p.put(spindle(0,0,0,dia,h-edge-1,1.15),'sleeve')
    p.put(post(0,0,h-edge-1,dia-2.2,1),'navy')
    p.put(ring(0,0,h-edge,dia,dia-3.5,edge),'sleeve')
    p.put(post(0,0,h-edge,dia-3.5,edge-.4),'graphite')
    if screw:
        p.put(post(0,0,-16,12,16),'steel','M12 stud')
        for i in (-1,1):
            x=i*11.1
            v=post(x,0,h-.4,13,4.9)
            p.put(v.cut(post(x,0,h+.5,5.3,6)),'aluminum','post')
        p.put(post(0,13.7,h-.4,5.1,.35),'black')
        p.put(box(11,-11,h-.4,5,.75,.15),'cotton')
        p.put(box(11,-11,h-.4,.75,5,.15).cut(box(11,-11,h-.6,5,.75,.6)),'cotton')
    else:
        for i in (-1,1):
            metal=joined(box(i*5,0,h-.4,3,1.,1.1),box(i*5,0,h+.7,1.45,.8,3.3))
            p.put(metal,'tin','snap terminal')
        p.put(box(-5,6,h-.4,4,.7,.11),'cotton')
    return {}
def r76(p,d):
    p.put(box(0,0,0,32,18,33,1.1),'cement')
    for x in [-13.75,13.75]:
        p.put(post(x,0,-30,.8,30),'tin','uncut lead')
    return {}
def relay(p,d):
    p.put(box(0,0,0,58.4,12.6,14.5,.62),'graphite')
    p.put(box(0,0,14.5,47,8.7,.05,.018),'cotton')
    p.put(post(-26,0,14.5,1.9,.05),'red')
    for u in [-1,1]:
        p.put(post(u*25.4,0,-3.2,.76,3.2),'tin','terminal')
        p.put(post(u*12.7,0,-3.2,.51,3.2),'tin','coil')
    return {}
def resistor(p,d):
    high=d['style']=='tr100'
    w,b,h=d['nominal']
    limit=d['extension']
    a=5.33 if high else 2.9
    hole=3.63 if high else 3.85
    px=10.16 if high else 5.08
    if high:blank=box(0,0,0,w,b,h,.48)
    else:
        blank=joined(box(0,0,0,w,b,h-6.25,.2),box(0,b/2-.60,h-6.25,w,1.2,6.25,.12))
    p.put(blank.cut(Part.makeCylinder(hole/2,b+1,V(0,-b/2-.5,h-a),Y)),'black')
    for i in (-1,1):
        x=i*px/2
        k=1.52 if high else .78
        wide=2.25 if high else 1.27
        e=3 if high else 4
        t=.68 if high else .6
        p.put(joined(box(x,0,-limit,k,t,limit-e),box(x,0,-e,wide,t,e)),'tin','lead')
    return {}
def axial(p,d):
    w,diameter,pin,length=d['nominal']
    p.put(spindle(0,0,0,diameter,w,diameter/4),'oxide')
    p.put(post(0,0,w,pin,length),'tin','lead')
    p.put(post(0,0,-length,pin,length),'tin','lead')
    return {}
POWER=dict(lrs=supply,stud=can,snap=can,r76=r76,relay=relay,tr100=resistor,tr35=resistor,cpf=axial,mfr=axial)
