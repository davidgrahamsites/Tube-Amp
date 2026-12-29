"""Independent two-node integration. Backward Euler samples. No device models."""
from itertools import product
from limits import VALUES,V,RATE,UP,C_W,C_X,C_MIN,C_MAX,OPEN,WIRE,I,corners


def wave(name,parts,cap,side,wire_to_rail,pin_to_rail,contact,steps=512):
    # Use the same extrema in one history and include contact motion.
    a,b,p=parts
    x,y,z=1/a if a else 0.,1/b,1/p
    cp=C_X if pin_to_rail else 0.
    cw=C_W if wire_to_rail else 0.
    u=v=0.
    top=bottom=peak=speed=0.
    histories=((0.,V,V/UP),(V,V,.004),(V,V/3,2*V/(3*RATE)),
               (V/3,V,2*V/(3*UP)),(V,V,.004),(V,0.,V/RATE))
    for k,(start,end,duration) in enumerate(histories):
        dt=duration/steps
        wire=C_W/dt
        pin=cap/dt
        d=(end-start)/steps
        for j in range(1,steps+1):
            s=start+j*d
            if a:
                moving=contact=='moving' and ((j-1)*4//steps+k)%2==1
                g=1/WIRE if moving or contact=='closed' else (1/OPEN if contact=='leaky' else 0.)
                f=wire*u+cw*d/dt+s*(x if name=='mute' else g)
                h=pin*v+cp*d/dt+side*I
                aa=x+y+g+wire
                bb=y+z+pin
                det=aa*bb-y*y
                u,w=(f*bb+h*y)/det,(f*y+h*aa)/det
            else:
                w=(pin*v+cp*d/dt+side*I+y*s)/(y+z+pin)
            speed=max(speed,abs(w-v)/dt)
            top=max(top,w-s)
            bottom=min(bottom,w)
            peak=max(peak,w)
            v=w
    return dict(upper_V=top,lower_V=bottom,highest_V=peak,slew_V_ms=speed/1000)


def run(steps):
    out={}
    for name in VALUES:
        rows=[]
        values=max(corners(name),key=lambda k:(k[0],-k[1],k[2]))
        cmds=('open','leaky','closed','moving')if values[0] else ('open',)
        for cap,side,wire,pin,contact in product((C_MIN,C_MAX),(-1,1),
                 (False,True)if values[0] else(False,),(False,True),cmds):
            r=wave(name,values,cap,side,wire,pin,contact,steps)
            r['open_J4_V']=r['highest_V'] if name=='sdz' and contact in ('open','leaky')else 0.
            r['closed_J5_V']=r['highest_V'] if name=='mute' and contact=='closed'else 0.
            rows.append(r)
        out[name]={k:(min if k=='lower_V'else max)(r[k]for r in rows)for k in rows[0]}
        out[name].update(histories=len(rows))
    return out


def separate(name,cap,side,pair,at_upper,steps):
    # Reproduce a conditional, already-disabled transition and a local collapse.
    from limits import faces
    from stage import HOLD
    a,b,p=max(corners(name),key=lambda t:(t[0],-t[1],t[2]))
    x,y,z=1/a if a else 0.,1/b,1/p
    g=1/OPEN if a else 0.
    d=faces(name)
    u=d['max_cmd_V'] if at_upper else d['cmd_min_V']
    v=d['max_pin_V'] if at_upper else d['lower_V']
    if name=='sdz' and at_upper:u,v=1.1,.8
    lowstep=highstep=ready=after=0.
    oldx=oldv=V
    for k,(endx,endv,duration) in enumerate(((HOLD,V,50e-6),(HOLD,V,.0062),
                                              (HOLD,0.,50e-6),(HOLD,0.,.004))):
        dt=duration/steps
        dx,dv=(endx-oldx)/steps,(endv-oldv)/steps
        wire=C_W/dt
        pin=cap/dt
        ic=wire*(dx if pair[0]=='feed'else dv)
        ip=C_X/dt*(dx if pair[1]=='feed'else dv)
        for j in range(1,steps+1):
            feed=oldx+j*dx
            if a:
                r=wire*u+ic+feed*(x if name=='mute'else g)
                h=pin*v+ip+side*I
                aa=x+y+g+wire
                dd=y+z+pin
                det=aa*dd-y*y
                u,w=(r*dd+y*h)/det,(aa*h+y*r)/det
            else:
                u=feed
                w=(pin*v+ip+side*I+feed*y)/(pin+y+z)
            if k<=1:highstep=max(highstep,abs(w-v)/dt)
            if k>=2:
                lowstep=max(lowstep,abs(w-v)/dt)
                after=max(after,abs(w))
            v=w
        if k==1:ready=max(abs(u),abs(v))
        oldx,oldv=endx,endv
    return dict(before_V_ms=highstep/1e3,after_V_ms=lowstep/1e3,
                held_V=ready,collapse_V=after)


def controlled(steps):
    checks=[]
    for name,cap,side,cable,pin,start in product(VALUES,(C_MIN,C_MAX),(-1,1),
        ('feed','power'),('feed','power'),(False,True)):
        if name=='mode'and cable=='feed':continue
        checks.append(separate(name,cap,side,(cable,pin),start,steps))
    out={key:max(row[key]for row in checks)for key in checks[0]}
    out['count']=len(checks)
    return out
