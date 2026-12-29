"""Short independent control waveforms. This is an illustrative diode law, not a maker model."""
from itertools import product
from electrical import V,S,I,D,CX,CABLE,OPEN,WIRE,NAMES,corners

KNEE=.21
G=.0001/(.24-KNEE)
# Segments last 50 µs each. The two middle ramps exercise a partial drop and recovery.
RAMPS=(0.,V,V/4,V,0.)
OPTIONS=('open','leaky','closed','moving')


def wave(name,values,pf,charge,polarity,contact,n=512,clamp=True,knee=KNEE):
    """Backward Euler. Solve the scalar piecewise linear pin current after eliminating u."""
    a,b,p=values
    dt=(V/S)/n
    x,y,z=1/a if a else 0.,1/b,1/p
    cable=CABLE/dt if a else 0.
    wire=cable if charge[0] else 0.
    added=D if clamp else 0.
    cp=(pf*1e-12+2*added)/dt
    cx=((CX if charge[1] else 0.)+added)/dt
    current=polarity*I
    u=v=0.
    high=low=peak=off=wire_excursion=0.
    hold=contact=='closed'
    opened=1/OPEN if contact=='leaky' else 0.
    play=name=='mute'
    for k,(start,end) in enumerate(zip(RAMPS,RAMPS[1:])):
        dv=(end-start)/n
        for j in range(1,n+1):
            rail=start+j*dv
            if a:
                if contact=='moving':hold=((k*n+j-1)*8//n)%2==1
                g=1/WIRE if hold else opened
                m=x+y+g+cable
                f=cable*u+wire*dv+(x if play else g)*rail
                den=cp+y+z-y*y/m
                rhs=cp*v+cx*dv+current+y*f/m
            else:
                den=cp+y+z
                rhs=cp*v+cx*dv+current+y*rail
            v=rhs/den
            if clamp:
                if v>rail+knee:v=(rhs+G*(rail+knee))/(den+G)
                if v<-knee:v=(rhs-G*knee)/(den+G)
            u=(f+y*v)/m if a else rail
            high=max(high,v-rail)
            low=min(low,v)
            peak=max(peak,v)
            if clamp:off=max(off,max(v-rail-knee,-knee-v)*G*1e6)
            wire_excursion=max(wire_excursion,u-rail,-u)
    return dict(high_V=high,low_V=low,peak_V=peak,forward_uA=off,wire_excursion_V=wire_excursion)


def check(n=512):
    out={}
    for pf in (100,150):
        rows=[]
        for name in NAMES:
            # Analytic proof covers continuous tolerances. Waveforms use one adverse set.
            a,b,p=max(corners(name),key=lambda q:(q[0],-q[1],q[2]))
            switches=OPTIONS if a else ('open',)
            for side,cx,cc,contact in product((-1,1),(False,True),(False,True)if a else(False,),switches):
                row=wave(name,(a,b,p),pf,(cc,cx),side,contact,n=n)
                row['open_start_V']=row['peak_V']if name=='sdz' and contact in ('open','leaky')else 0.
                row['play_start_V']=row['peak_V']if name=='mute' and contact=='closed'else 0.
                rows.append(row)
        out[str(pf)]={key:(min if key=='low_V'else max)(x[key]for x in rows)for key in rows[0]}
        out[str(pf)].update(count=len(rows),steps_per_ramp=n)
    return out


def experiment():
    """A failed high knee provides a concrete rejection test."""
    values=max(corners('mute'),key=lambda q:(q[0],-q[1],q[2]))
    return {str(pf):{label:wave('mute',values,pf,(False,False),1,'open',2048,active,knee)
            for label,active,knee in [('no_parts',False,.21),('trial',True,.21),('cold_stress',True,.32)]}
            for pf in (100,150)}
