"""Solve the two loading networks and the response relative to the fitted F controls."""
from itertools import product
from math import pi

R=(4.465e6,4.935e6)
T=(.99,1.01)
RS=(494.01,503.99)
RI=(48000.,72000.)


def dc(vp,top,bottom,branches):
    # Each leg has one 4.7 megohm resistor on each side of an optical contact and R18 or R19.
    taps=[]
    for ri,bias,i,film,pin,series in branches:
        r=1./(1./pin+1./(film+series))
        taps.append((ri,r,bias+ri*i))
    b=(vp/top+sum(e/(ri+r) for ri,r,e in taps))/(1./top+1./bottom+sum(1./(ri+r)for ri,r,e in taps))
    return b,*((e*r+b*ri)/(ri+r) for ri,r,e in taps)


def offset(current_nA,bias):
    trials=0
    peak=0.
    vals=[]
    for v,t,b,ri1,ri2,f1,f2,p1,p2,s1,s2,pol in product(
        (14.25,15.75),T,T,RI,RI,R,R,R,R,(494.01,516.49),(494.01,516.49),(-1.,1.)):
        i=current_nA*1e-9*pol
        park,a,n=dc(v,86400*t,21600*b,[(ri1,bias,i,f1,p1,s1),(ri2,bias,-i,f2,p2,s2)])
        trials+=1
        vals.extend((a,n))
        x=abs(a-n)
        if x>peak:
            peak=x
            worst=dict(VP=v,PARK=park,P=a,N=n,ri=[ri1,ri2],series=[s1,s2],film_R=[f1,f2],pin_R=[p1,p2])
    return dict(trials=trials,bias_V=bias,unequal_nA_per_pin=current_nA,
                interval_V=[min(vals),max(vals)],difference_mV=1000*peak,at_20dB_mV=10000*peak,worst=worst)


def inputs(f,params,park_r):
    """Eliminate each film and pin pair before solving the common bias node."""
    s=2j*pi*f
    legs=[]
    for i,(ri,film,series,pin_c,rf,rp)in enumerate(params):
        a=1./series
        g1,g2=1./rf,1./rp
        y=s*film
        u=y+a+g1
        v=a+1./ri+s*pin_c+g2
        det=u*v-a*a
        x=y if i==0 else 0.
        legs.append((v*x/det,a*x/det,(v*g1+a*g2)/det,(a*g1+u*g2)/det,g1,g2))
    b=sum(a*e+c*h for a,c,d,g,e,h in legs)/(1./park_r+sum(e*(1-d)+h*(1-g) for a,c,d,g,e,h in legs))
    values=[c+g*b for a,c,d,g,e,h in legs]
    return values[0]-values[1]


def filter_stage(f,corner,added,cg_pf=0.,front_ohm=.7,source=0.):
    # Two grounded dividers and the unity follower. Cg is the input group to EQMID.
    s=2j*pi*f
    r3,r4,r5,r6,c1,cf,cg=corner[:7]
    z=source+1/(s*c1)
    gain=1.
    if added:
        gain=4.7e6/(z+4.7e6)
        z=z*gain
        r3+=front_ohm
    z+=r3
    k=r4/(r4+z)
    r=r5+z*k
    return gain*k/(1+s*(cg+cg_pf*1e-12)*(r+r6+s*r*r6*cf))


def matched(f,corner,series,ron,cap_pf,park,added):
    s=2j*pi*f
    ri,c=corner[7:]
    if not added:
        return ri/(ri+series+1/(s*c))
    # For the same source and return loads, common reference motion cancels by subtraction.
    z=1/(1/ri+1/park+s*cap_pf*1e-12)
    branch=z+series+ron
    return (s*c)/(s*c+1/park+1/branch)*z/branch


def change(f,corner,series,ron,cap,park,front,delta_pf=0.):
    old=filter_stage(f,corner,False)*matched(f,corner,series,0.,0.,park,False)
    new=filter_stage(f,corner,True,delta_pf,front)*matched(f,corner,series,ron,cap,park,True)
    return abs(new/old)


def endpoints(fits,levels,limits,delta_pf):
    out=[]
    for fit,level,sign in zip(fits,levels,(1,-1),strict=True):
        before,after=fit['corner']['before'],fit['corner']['after']
        trials=[]
        for rs,r,c,p,q in product(RS,(0.,12.5),(440.,500.),R,(0.,.7)):
            k=(rs,r,c,p,q,delta_pf)
            cal=change(1000.,before,*k)
            normalized=[change(f,after,*k)/cal for f in (20.,1000.,20000.)]
            fb=fit['rf_ohm']
            initial=fit['initial_leg_ohm']
            # The initial trim targets the original 1 kHz magnitude. Keep it through the second corner.
            trim=fb/((1+fb/initial)/cal-1)-9100.
            estimate=level*normalized[-1]
            margin=sign*(estimate-limits[0 if sign==1 else 1])
            trials.append((margin,trim,cal,*normalized))
        labels=('margin_V','trim_ohm','raw_kHz','at_20Hz','at_1kHz','at_20kHz')
        out.append(dict(level_V=level,trial_count=len(trials),**{
            n:[min(values),max(values)]for n,values in zip(labels,zip(*trials),strict=True)}))
    return out


def asymmetry():
    # Opposite values at the two chip inputs, evaluated against their own bare F branch.
    rows=[]
    legs=list(product(RI,(1.35e-6,1.65e-6),RS,(0.,12.5),(440e-12,500e-12),R))
    for x,y in product(legs,repeat=2):
        model=[(ri,c,rs+rw,cp,rp,rp)for ri,c,rs,rw,cp,rp in (x,y)]
        def ratio(f):
            bare=x[0]/(x[0]+x[2]+1/(2j*pi*f*x[1]))
            return abs(inputs(f,model,17280.)/bare)
        initial=ratio(1000.)
        rows.append((initial,ratio(20.)/initial,ratio(20000.)/initial))
    return dict(cases=len(rows),**{key:[min(col),max(col)]for key,col in zip(
        ('raw_1kHz','normalized_20Hz','normalized_20kHz'),zip(*rows),strict=True)})


def result(fits,levels,limits):
    values=[]
    for step in range(-70,11):
        data=endpoints(fits,levels,limits,.01*step)
        values.append((min(x['margin_V'][0] for x in data),.01*step,data))
    margin,delta,cases=max(values)
    return dict(offset=[offset(i,v) for v,i in ((3.,0.),(3.,10.),(3.,250.),(2.5,10.),(3.5,10.))],
        input_loading=asymmetry(),baseline=endpoints(fits,levels,limits,0.),points=len(values),
        trial_Cg_delta_pF=delta,trial_margin_V=margin,trial=cases,
        positive_shifts_pF=[v for m,v,_ in values if m>0])
