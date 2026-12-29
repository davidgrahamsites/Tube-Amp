"""Speaker drawing and received spring tank. Keep support details separate from the measured outline."""
from forms import *
def schedule(d):
    return [
        d('SPK','driver','FaitalPRO 8FE200 · 8 Ω','8-inch driver trial','speaker','spk',[209.2,209.2,89],
          'Use a 196.9 mm bolt circle with eight radial slots. The 115.3 mm motor and 89 mm overall depth follow the drawing. The basket windows, gasket, cone and terminals show the general form. Check the real terminals, seal and suspension travel.',datum='Front of rim'),
        d('TANK','tank','Mable M8EB2C1B','Spring reverb tank','tank','tank',[149.5,60,36.5],
          'Use the three reported outside dimensions. The photos show three springs and two sockets. The spring pitch, jack centers and mounting details are illustrative. Verify the mounting template separately. Leave the RCA plug and cable approach outside this size.',basis='Reported size',more=['tankfront','tankbase'],datum='Bottom of case'),
        d('MID','V5 V6','Yageo MF0207 · 100 Ω','Heater midpoint resistors','midpoint','mfbody',[6.3,2.4,2.4],
          'Use only the nominal body profile. The leads are illustrative. Check lead forming and insulation at both valve sockets.',basis='Family',datum='Body center')]
def taper(r1,r2,h,z):
    return Part.makeCone(r1,r2,h,V(0,0,z))
def section(outer1,outer2,z,h,r):
    return taper(outer1,outer2,h,z).cut(taper(outer1-r,outer2-r,h,z))
def speaker(p,s):
    rim=ring(0,0,0,209.2,176,8)
    pts=[]
    for a in range(0,360,45):
        rim=rim.cut(turn(capsule(98.45,0,-1,9.4,5.5,10),a))
        pts.append([*cart(98.45,a),1])
    p.put(rim,'enamel')
    p.put(ring(0,0,8,176,166,5),'alloy')
    # Four large windows with curved ends. The cone is stationary in the model.
    cage=section(86,54,13,31,2.55)
    for a in (0,90,180,270):
        slot=box(70,0,16,72,62,23)
        edges=[e for e in slot.Edges if e.BoundBox.XLength>71]
        cage=cage.cut(turn(slot.makeFillet(8,edges),a))
    p.put(cage,'frame')
    p.put(section(83,26,5.5,36,1.1),'graphite')
    p.put(ring(0,0,2,176,164,3.5),'black')
    p.put(post(0,0,36.9,48,4.6),'ink')
    p.put(section(54,44,44,10.3,3.5),'alloy')
    for z,d,h,color in [(54.3,110,8,'steel'),(62.3,115.3,13,'enamel'),(75.3,110,8,'steel'),(83.3,60,5.7,'frame')]:
        p.put(post(0,0,z,d,h),color)
    p.put(box(0,63.0,38,31,5,3.0),'phenolic')
    for i in (-1,1):
        p.put(box(i*12,63,41,5.3,.7,7.8),'red' if i<0 else 'tin')
    return dict(datums=pts,probe=2.5)
def spring(y):
    h=Part.makeHelix(1.8,61.2,1.75)
    c=Part.Wire([Part.makeCircle(.18,V(1.75,0,0),V(0,1,.1637))])
    a=Part.Wire(h.Edges).makePipeShell([c],True,True)
    a.rotate(V(),Y,90)
    a.translate(V(-30.6,y,13))
    return a
def jack(x,z,d,bore,n,offset=-21):
    a=ring(0,0,0,d,bore,n)
    a.rotate(V(),X,90)
    a.translate(V(x,offset,z))
    return a
def tank(p,s):
    case=roundxy(0,4.5,4.5,128,51,31.92,1.2).cut(box(0,4.5,3.5,125.8,48.8,31.8))
    for i in (-1,1):
        x=69.375*i
        foot=roundxy(x,4.5,4.5,10.75,47,1.1,3)
        for t in (-10,0,10):foot=foot.cut(post(x,t+4.5,4,4,2))
        p.put(foot,'ink')
        p.put(ring(x,4.5,0,10.2,4,4.5),'ceramic')
        p.put(jack(i*21,18,11.5,6.4,2),'ceramic')
        p.put(jack(i*21,18,8,6.4,7,-23),'tin')
        p.put(jack(i*21,18,6.4,3.4,7.8,-22),'red'if i<0 else 'white')
        for dx in (-10,10):p.put(jack(i*21+dx,18,3.4,1.6,.5),'gold')
        p.put(box(i*37,4.5,10,2,27,9),'steel')
        p.put(roundxy(i*44,4.5,9,12,16,9,1.4),'ceramic')
        p.put(box(i*44,4.5,18,10,14,3),'red' if i<0 else 'blue')
    p.put(case,'enamel')
    p.put(roundxy(0,5,36.42,33,12,.08,1.3),'ceramic')
    p.put(box(0,4.5,21,96,24,1.2),'steel')
    for y in (-.5,4.5,9.5):
        p.put(spring(y),'tin')
        for i in (-1,1):p.put(bar(33.4*i,y,13,.28,5.2),'brass')
    return {}
def midpoint(p,s):
    p.put(bar(0,0,0,2.4,6.3),'blue')
    for i in (-1,1):p.put(bar(7.15*i,0,0,.55,8),'tin')
    return {}
METHODS=dict(speaker=speaker,tank=tank,midpoint=midpoint)
