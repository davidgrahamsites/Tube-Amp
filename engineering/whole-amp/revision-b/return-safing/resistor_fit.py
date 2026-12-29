"""Set the cold ratio with a shunt across R6 and a fixed 47 pF C9. Test fit errors separately."""
from itertools import combinations_with_replacement
import numpy as np
from population import grid,scale,ports,terminal
from calibration import target
from fitted import matrix,BOARDS,solve


def inventory():
    # Each pair holds one resistor or two parallel resistors. Place two pairs and one part in series.
    # Zero means leave this series section out. It does not mean short a fitted resistor.
    stock=[10e3,22e3,24.9e3,33e3,43.2e3,100e3,1e6,2e6,4.7e6]
    groups={0.:[],**{r:[r] for r in stock}}
    for x,y in combinations_with_replacement(stock,2):
        groups.setdefault(x*y/(x+y),[x,y])
    values={}
    for a,b in combinations_with_replacement(groups,2):
        for z in [0.]+stock:
            value=a+b+z
            if value<250000:continue
            item=[x for x in (groups[a],groups[b],[z]if z else [])if x]
            if value not in values or sum(map(len,item))<sum(map(len,values[value])):
                values[value]=item
    return values


def nearest(r,bank):
    levels=np.array(sorted(bank))
    i=np.clip(np.searchsorted(levels,r),1,len(levels)-1)
    return np.where(abs(r-levels[i])<abs(r-levels[i-1]),levels[i],levels[i-1])


def apply(x,shunt):
    v=x.copy()
    v[...,3]=1/(1/x[...,3]+1/shunt)
    return v


def find(cold,c,ratio,front,drive):
    def value(g):
        v=cold.copy()
        v[:,3]=1/(1/v[:,3]+g)
        return abs(ports(20000,v,c,0.,front)/ports(1000,v,c,0.,front))*drive
    x=np.zeros(len(cold))
    for _ in range(4):
        base=value(x)
        x+=(ratio-base)*1e-8/(value(x+1e-8)-base)
    assert np.max(abs(value(x)-ratio))<1e-12
    return 1/x


def calculate(i,fit,reflevel,lim,board,branches,goal,error,bank,pad,ratio_error):
    sign=(1,-1)[i]
    cold,drifts=grid()
    # Require measured C7+C8 of 736 to 737 pF. Allow the full ±1% C9 tolerance.
    cold[:,6]=np.where(cold[:,6]<780e-12,782.53,784.47)*1e-12
    c=matrix(branches[board])
    # Fixed trial capacitance across the R6 shunt lands. Treat no AC node as a new ground.
    c[2,2]+=pad
    c[2,3]-=pad
    c[3,2]-=pad
    c[3,3]+=pad
    def ref(f,stage):
        parts=fit['corner'][stage]
        base=matrix(branches[('heavier','lighter')[i]])
        v=solve(f,parts,base,np.zeros(1),0.,False,np.zeros((1,5)))
        return abs(v[0]*parts[7]/(499+parts[7]+1/(2j*np.pi*f*parts[8])))
    ion=(0.,12.5)[i]
    cp=470*(1+sign*.02)+(100.,0.)[i]
    r=499*(1+sign*.01)
    def pin(f):
        return terminal(f,cold,ion,cp,r)
    desired=goal*(1-sign*ratio_error)
    wanted=find(cold,c,desired,.7*i,abs(pin(20000)/pin(1000)))
    assert min(wanted)>0
    pick=nearest(wanted,bank)
    worst=None
    max_quant=0.
    for mult in (1.,1+sign*.01):
        actual=pick*mult
        parts=apply(cold,actual)
        h1=abs(ports(1000,parts,c,0.,.7*i)*pin(1000))
        h20=abs(ports(20000,parts,c,0.,.7*i)*pin(20000))
        delta=abs(h20/h1/desired-1)
        if mult==1.:
            max_quant=float(delta.max())
            continue
        # Include static quantization and ±1% branch error, then a separate 1 kHz gain-setting budget.
        gain,travel,shunts=scale(fit,h1/ref(1000,'before')/(1-sign*error),sign,57.75)
        base=ref(20000,'after')
        for j in range(0,len(cold),32):
            a=slice(j,j+32)
            x=apply(cold[a,None,:]+drifts[None,:,:],actual[a,None]*(1+sign*.006))
            v=ports(20000,x,c,0.,.7*(1-i))
            p=terminal(20000,x,12.5-ion,cp*(1+sign*.0018),r*(1+sign*.0015))
            level=reflevel*gain[a,None]*abs(v*p)/base
            margin=sign*(level-lim)
            u,z=np.unravel_index(margin.argmin(),margin.shape)
            if worst is None or margin[u,z]*1000<worst['margin_mV']:
                idx=j+u
                worst=dict(margin_mV=float(1000*margin[u,z]),initial_index=int(idx),drift_index=int(z),
                      level=float(level[u,z]),fitted_ohm=float(wanted[idx]),used_ohm=float(pick[idx]),
                      groups=bank[pick[idx]])
    return dict(land_pF=pad,ratio_error=ratio_error,board=board,endpoint=i,count=len(cold)*len(drifts),worst=worst,
          quantization_pct=100*max_quant,full_error_pct=100*float(delta.max()),
          range_ohm=[float(wanted.min()),float(wanted.max())],selected_ohm=[float(pick.min()),float(pick.max())],
          wiper_ohm=travel,RV_shunt_ohm=shunts)


def run(fits,levels,limits,boards):
    bank=inventory()
    goal=target(boards)
    rows=[calculate(i,fits[i],levels[i],limits[i],b,boards,goal,.0005,bank,pad,.0005)
          for b in BOARDS for i in (0,1) for pad in (.10,.30)]
    return dict(cases=sum(r['count']for r in rows),ratio_target=goal,options=len(bank),rows=rows,
          min_margin_mV=min(r['worst']['margin_mV']for r in rows))
