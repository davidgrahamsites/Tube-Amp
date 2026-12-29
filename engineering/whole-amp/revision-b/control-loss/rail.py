"""A passive pin, a two-node pullup and the worst passive enable-contact release."""
from itertools import product
from math import exp,expm1,inf,sqrt

V=15.75
LIMIT=.30
PF=(10,50,100)
MS=(.1,1.,5.)
PIN=(99000.,101000.)
SHUNT=(32670.,33330.)


def pair(r):
    return (.99*r,1.01*r)


def parallel(x,y):
    return x*y/(x+y)


def lag(tau,t):
    return -tau*expm1(-t/tau) if tau else 0.


def poles(a,b):
    long=.5*(a+sqrt(a*a-4*b))
    return long,b/long


def falling(ra,rb,rp,cp,cc,t):
    # ra from the rail to the command, rb from the command to the pin, rp to ground.
    alpha=1/(1+(ra+rb)/rp)
    first=alpha*(cp*(ra+rb)+cc*ra*(1+rb/rp))
    second=alpha*cc*cp*ra*rb
    slow,fast=poles(first,second)
    y=alpha*V/t*(slow*lag(slow,t)-fast*lag(fast,t))/(slow-fast)
    bound=alpha*V/t*first
    assert 0<=y<=bound+1e-11
    return y,bound


def release(r10,r11,r12,cp,cc,t):
    # An ideal supply contact can force SD_CMD up to the rail, but cannot drive past it.
    # For a falling rail, allow the contact to conduct in the helpful direction only.
    # Follow the rail until maintaining this voltage would require reverse contact current.
    assert cp>0 and cc>=0 and t>0
    slope=V/t
    alpha=r12/(r11+r12)
    tau=cp*parallel(r11,r12)
    def needed(seconds):
        v=V-slope*seconds
        p=alpha*(v+slope*lag(tau,seconds))
        return v/r10+(v-p)/r11-cc*slope
    a,b=0.,t
    if needed(0)>0:
        for _ in range(54):
            q=.5*(a+b)
            if needed(q)>0:a=q
            else:b=q
    u=V-slope*a
    p=alpha*(u+slope*lag(tau,a))
    if cc==0:
        return p*exp(-(t-a)/(cp*parallel(r12,r10+r11))),a
    deriv=((u-p)/r11-p/r12)/cp
    # Solve the unforced two-node RC decay after release.
    den=r10+r11+r12
    first=cc*r10*(r11+r12)/den+cp*r12*(r10+r11)/den
    second=cc*cp*r10*r11*r12/den
    slow,fast=poles(first,second)
    coeff=(deriv+p/fast)/(1/fast-1/slow)
    y=coeff*exp(-(t-a)/slow)+(p-coeff)*exp(-(t-a)/fast)
    assert 0<=y<=V
    return y,a


def compare(r13=22000.,mute=43200.,mode=33000.):
    out=[]
    for pf,ms in product(PF,MS):
        cp,t=pf*1e-12,ms*.001
        def mu(c):
            return max(falling(x,y,p,cp,c*1e-12,t)for x,y,p in product(pair(r13),PIN,pair(mute)))
        def sd(c):
            return max(release(x,y,p,cp,c*1e-12,t) for x,y,p in product(PIN,PIN,SHUNT))
        def mod(shunt):
            return max(falling(0,y,p,cp,0,t)[0]for y,p in product(PIN,pair(shunt)))
        m=mu(100)
        s=sd(100)
        out.append(dict(chip_pF=pf,fall_ms=ms,old_mute_V=falling(max(PIN),max(PIN),inf,cp,0,t)[0],
            old_mode_V=mod(inf),mute_V=mu(0)[0],mode_V=mod(mode),sdz_closed_V=mod(33000.),sdz_V=sd(0)[0],
            mute_100pF_V=m[0],mute_100pF_bound_V=m[1],sdz_100pF_V=s[0],sdz_release_us=s[1]*1e6))
    return out


def command_cap(ra,rb,rp,cp,t):
    # Maximum added C to ground from the first-moment bound over the full fall.
    alpha=rp/(ra+rb+rp)
    return (LIMIT*t/(V*alpha)-cp*parallel(ra+rb,rp))/parallel(ra,rb+rp)


def coupling(rground,rseries,rpin,cable,t):
    # Open command. Worst DC transfer of the negative ramp current.
    trans=max(x*z/(x+y+z)for x,y,z in product(rground,rseries,rpin))
    return dict(Z_ohm=trans,negative_bound_V=-cable*V*trans/t,
                max_cross_pF=LIMIT*t/(V*trans)*1e12)


def wire():
    cp=cc=100e-12
    t=.0001
    mute=list(product(pair(22000.),PIN,pair(43200.)))
    enable=list(product(PIN,PIN,SHUNT))
    values=[]
    for wire,ms in [(0,.1),(100,.1),(200,.1),(250,.1),(1000,.1),(100,.05)]:
        c,d=wire*1e-12,ms*.001
        y=max(falling(*q,cp,c,d)[0]for q in mute)
        z=max(release(*q,cp,c,d)[0]for q in enable)
        values.append(dict(cmd_pF=wire,fall_ms=ms,mute_V=y,sdz_V=z))
    name='mode','mute','sdz'
    neg=[0.,coupling(pair(22000.),PIN,pair(43200.),cc,t),coupling(PIN,PIN,SHUNT,cc,t)]
    pos=[max(falling(0,y,p,cp,0,t)[1]for y,p in product(PIN,SHUNT)),
         max(falling(*q,cp,cc,t)[1]for q in mute),
         max(release(*q,cp,cc,t)[0]for q in enable)]
    paths=[parallel(max(PIN),max(SHUNT)),
           parallel(123220.,43632.),parallel(202000.,33330.)]
    currents={}
    for n,a,b,r in zip(name,pos,neg,paths):
        lo=b['negative_bound_V'] if b else 0.
        currents[n]=dict(Z_ohm=r,residual_V=a,minimum_bound_V=lo,
            pin_source_limit_uA=(LIMIT-a)/r*1e6,pin_sink_limit_uA=(LIMIT+lo)/r*1e6,
            direct_rail_budget_pF=(LIMIT+lo)/r*t/V*1e12)
    min_shunt=2/((14.25-2)/202000.-50e-6)
    return dict(pin_pF=100,scan=values,mute_to_rail=neg[1],sdz_to_rail=neg[2],
        mute_ground_max_pF=min(command_cap(*q,cp,t)for q in mute)*1e12,
        leakage=currents,old_pull_required_shunt_ohm=min_shunt,
        old_pull_shunt_V=falling(101000.,101000.,min_shunt,cp,0,t)[0])


if __name__=='__main__':
    for q in compare():print(*[round(v,6)for v in q.values()])
