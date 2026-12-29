"""Assembled valve gauges. The lead ends sit inside the socket and add no second base height."""
from forms import *

def envelope(p,large):
    # Dimensions refer to the base and maximum glass crown. The internal plates are illustrative.
    size,base,crown=(33.3,17,98) if large else (22,0,49.2)
    shoulder=crown if large else crown-3.5
    glass=spindle(0,0,base,size,shoulder-base,5.4 if large else 3.)
    inner=spindle(0,0,base+.65,size-1.18,shoulder-base-1.3,4.78 if large else 2.51)
    if large:
        p.put(spindle(0,0,0,32.7,base,.79),'phenolic','valve base')
        p.put(ring(0,0,6.5,32.94,32.7,.7),'brass','valve collar')
    else:
        p.put(Part.makeCone(2.47,.51,3.5,V(0,0,shoulder)),'glass','glass')
    p.put(glass.cut(inner),'glass','glass')
    h1=base+(11 if large else 7)
    h2=shoulder-(17 if large else 11)
    for z in [h1,h2]:p.put(post(0,0,z,size*.795,.44),'silicone','mica')
    for sign in [-1,1]:
        x=sign*(6.06 if large else 4)
        b=7.2 if large else 4.75
        depth=15.2 if large else 8.3
        wall=box(x,0,h1+.44,b,depth,h2-h1-.44,.72)
        wall=wall.cut(box(x,0,h1,b-1.,depth-1.,h2-h1+2))
        for t in (.23,.39,.61,.77):
            wall=wall.cut(box(x,0,h1+t*(h2-h1),b+2,2,1.3))
        p.put(wall,'graphite','plate')
        p.put(post(x,0,h1+.44,1.22,h2-h1-.44),'steel','electrode')
        for yy in [-.19,.19]:
            p.put(post(x+yy*depth,0,base+1.9,.5,h1-base-1.9),'brass','support')
        p.put(post(x,0,h2+.44,.62,3),'tin','support')
    p.put(ring(0,0,h2+3.44,size*.62,size*.55,.61),'getter','getter')
    p.put(post(0,0,shoulder-2.25,size*.615,.71),'strap','flash')
def valve(p,d):
    big=d['style']=='octal'
    envelope(p,big)
    # Preserve the ST-2 uncertainty. The tab ends show the space limit at 45 degrees.
    depth=22.8 if big else 16.5
    topdia=30 if big else 18.5
    underdia=25.4 if big else 16.7
    seat=4. if big else 5.3
    lower=13.5 if big else 8.5
    p.put(post(0,0,-seat,topdia,seat),'ink','socket')
    p.put(post(0,0,-lower,underdia,lower-seat),'ink','socket')
    if big:
        p.put(ring(0,0,-14.5,12.8,8,1),'graphite','socket')
        saddle=ring(0,0,-5,34,underdia,1)
        for sign in (-1,1):
            saddle=joined(saddle,capsule(sign*20,0,-5,10,10,1),box(sign*17.6,0,-5,6,10,1))
            saddle=saddle.cut(capsule(sign*20,0,-5.5,5.3,3.5,2))
        p.put(saddle,'saddle','40 mm saddle')
    else:
        saddle=ring(0,0,-5.6,23.6,underdia,.3)
        # The drawing gives ear radii and bore size. Leave centers undrilled.
        for sign in (-1,1):
            saddle=joined(saddle,box(sign*12,0,-5.6,5,7,.3),post(sign*14.36,0,-5.6,7,.3))
        p.put(turn(saddle,45),'saddle','undrilled saddle')
    for n in range(8 if big else 9):
        deg=(20+n*45)if big else(36+n*36)
        r=8.6 if big else 7.15
        x,y=cart(r,deg)
        p.put(post(x,y,-lower-1.4,2.04 if big else 1.43,1.4),'brass','socket terminal')
        tab=box(0,0,-depth,.48,3.35 if big else 2.6,depth-lower-1.4,.12)
        tab=tab.cut(Part.makeCylinder(.84 if big else .6,2,V(-1,0,2-depth),X))
        p.put(radial(tab,r,deg),'tin' if big else 'brass','socket terminal')
    if big:return dict(datums=[[-20,0,-5],[20,0,-5]],probe=1.56)
    return {}
def schedule(device):
    return [
        device('V12','V1 V2 V3 V4','ECC83S + VTB9-ST-2','Preamp tube and socket','noval','ecc83',[22,22,49.2],
               'Use a 49.2 mm glass limit plus 16.5 mm for the socket and terminals. The undrilled saddle shows the 45° fit study. The manufacturer omits the ST-2 pitch. Confirm its centers, indexing, shield and removal space. Internal plates are illustrative.',
               more=['vtb9'],basis='Stack study',datum='Tube seat',extension=16.5),
        device('V56','V5 V6','EL34 + VTB8-ST','Output tube and socket','octal','el34',[33.3,33.3,98],
               'Use 98 mm to the base plus 22.8 mm to terminal ends. The socket feet span 40 mm between centers. The retainer has no confirmed mounting pitch. Check heat, vibration, indexing and removal. Internal plates are illustrative.',
               more=['vtb8'],basis='Stack study',datum='Tube seat',extension=22.8)]
TUBES=dict(noval=valve,octal=valve)
