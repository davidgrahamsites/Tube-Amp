"""Independent guard taps with 2.048 V reference and precision analog amplification."""
from itertools import product
from math import pi,log
# Each channel uses a high-impedance op amp input and a buffered 1.024 V center.
# name, top Ω over 10 kΩ, gain resistance over 1 kΩ, initial, healthy floor, qualifying low
RAILS=[('raw',199000,6040,26.40,23.08,20.703746227),
       ('logic',21000,10000,3.366,3.234,3.11605),
       ('reference',13600,10000,2.505,2.495,2.36495),
       ('control',35500,10000,5.25,4.730,4.52)]
S=(-1,1)
def taps(profile):
    bank={}
    for name,top,r,hi,good,low in RAILS:
        lo_trip,hi_ready,peak,max_tau,max_gain,max_load=999,0,0,0,0,0
        count=0
        for a,b,c,d,e,f,h,i,j,k,m,n,q in product(S,repeat=13):
            count+=1
            u=lambda sign:1+sign*profile
            high=top*u(a)
            bottom=10000*u(b)
            g=bottom/(high+bottom)
            gain=1+r*u(c)/(1000*u(d))
            ra=4990*u(e)
            rb=4990*u(f)
            center=(2.048*(1+.002*h)/ra+i*100e-9)/(1/ra+1/rb)+j*.0001
            error=k*.0001+m*25e-9*r*u(c)/gain
            leak=25e-9*n
            def source(x):return (center+(.010*q+x)/gain-error)/g+high*leak
            lo_trip=min(lo_trip,source(-.020))
            hi_ready=max(hi_ready,source(.020))
            peak=max(peak,center+gain*(g*(hi-high*leak)+error-center))
            max_tau=max(max_tau,high*g*.0001)  # Ω × 100 pF in microseconds
            max_gain=max(max_gain,gain)
            max_load=max(max_load,hi/(high+bottom)*1e3)
        bank[name]=dict(top_Ohm=top,feedback_Ohm=r,corners=count,full_V=lo_trip,ready_V=hi_ready,
            healthy_V=good,loss_V=low,peak_V=peak,initial_V=hi,margin_V=good-hi_ready,
            lead_V=lo_trip-low,tau_us=max_tau,gain=max_gain,source_mA=max_load)
    return bank

def window(profile):
    # Window each original 1.25 V bank midpoint from the guard reference.
    done={}
    for label,top in [('low',7150),('high',5620)]:
        limits=[]
        for a,b,c,d,e in product(S,repeat=5):
            h=top*(1+a*profile)
            l=10000*(1+b*profile)
            limits.append((2.048*(1+c*.002)/h+d*100e-9)/(1/h+1/l)+e*.010)
        done[label]=dict(corners=len(limits),min_V=min(limits),max_V=max(limits))
    return done

def dynamics(r,bw=1,rate=None):
    # Synthetic finite step or monotone ramp held at the qualifying endpoint.
    a,b=r['tau_us'],r['gain']/(2*pi*bw)
    hi,lo=r['initial_V'],r['loss_V']
    def step(t):
        from math import exp
        return 1-(a*exp(-t/a)-b*exp(-t/b))/(a-b)
    def integral(t):
        from math import exp
        if t<=0:return 0.
        return t-(a*a*(1-exp(-t/a))-b*b*(1-exp(-t/b)))/(a-b)
    assert lo<r['full_V']<hi
    end=0 if not rate else 1000*(hi-lo)/rate
    def value(t):
        if not rate:return hi-(hi-lo)*step(t)
        return hi-(rate/1000)*(integral(t)-integral(t-end))
    lower,upper=0,end+100*(a+b)
    for _ in range(60):
        at=.5*(lower+upper)
        if value(at)>r['full_V']:lower=at
        else:upper=at
    assert abs(value(upper)-r['full_V'])<1e-6
    return upper-end

def self_window():
    # A separate gross watch on the guard 1.024 V midpoint. It uses the local 3.3 V.
    d={}
    for name,rt in [('low',26000),('high',18700)]:
        p=[]
        for a,b,c,e,h in product(S,repeat=5):
            top=rt*(1+a*.0025)
            bot=10000*(1+b*.0025)
            p.append((3.3*(1+.02*c)/top+e*100e-9)/(1/top+1/bot)+h*.010)
        d[name]=dict(min_V=min(p),max_V=max(p),corners=len(p))
    assert d['low']['max_V']+.020<1.018 and d['high']['min_V']-.020>1.030
    return d

def evaluate():
    d=taps(.0025)
    for r in d.values():
        assert min(r['margin_V'],r['lead_V'])>0 and r['peak_V']<3.234-.30
        r['step_us']=dynamics(r)
        r['slow_stress_us']=dynamics(r,.01)
        r['ramp_endpoint_delay_us']=[dynamics(r,rate=s) for s in (.1,1,5,20)]
        assert r['step_us']<5.1
    w=window(.0025)
    assert w['low']['min_V']-.020>1.136 and w['high']['max_V']+.020<1.374
    assert w['low']['max_V']+.020<1.244 and w['high']['min_V']-.020>1.256
    # 2500 ohm source resistance and 100 pF on a midpoint.
    w['low']['step_us']=.25*log((1.256-1.136)/(w['low']['min_V']-.020-1.136))
    w['high']['step_us']=.25*log((1.374-1.244)/(1.374-w['high']['max_V']-.020))
    return dict(rails=d,bank_windows=w,guard_window=self_window())

