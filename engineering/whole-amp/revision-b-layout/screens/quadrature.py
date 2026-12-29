"""Independent interpolation checks for the terminal capture. No solver invocation."""
import numpy as np
from pulse_heat import signals


def product(t,u,i):
    """Compare the product at endpoints with the product of two linear interpolants."""
    dt=np.diff(t)
    norm=t[-1]-t[0]
    endpoint=float(np.trapezoid(u*i,t)/norm)
    correction=dt*np.diff(u)*np.diff(i)/6
    # The midpoint rule combined with endpoint samples integrates a quadratic exactly.
    midpoint=(u[:-1]+u[1:])*(i[:-1]+i[1:])/4
    simpson=(endpoint+2*float(np.sum(dt*midpoint)/norm))/3
    exact=endpoint-float(np.sum(correction)/norm)
    assert abs(exact-simpson)<1e-10
    return dict(endpoint=endpoint,linear_product=exact,difference=exact-endpoint,
                unsigned_change=float(np.sum(np.abs(correction))/norm))


def recalculate(t,e,model,order):
    """Interpolate the three electrode voltages, then evaluate the nonlinear model."""
    nodes,weights=np.polynomial.legendre.leggauss(order)
    dt=np.diff(t)/(t[-1]-t[0])
    totals=np.zeros(4)
    start=(e.a[:-1],e.s[:-1],e.g[:-1])
    steps=(np.diff(e.a),np.diff(e.s),np.diff(e.g))
    for x,w in zip(nodes,weights):
        a,s,g=[y+(1+x)*dy/2 for y,dy in zip(start,steps)]
        ia,i2,i1=model.currents(a,s,g)
        for j,q in enumerate((a*ia,s*i2,g*i1,i1)):
            totals[j]+=w*.5*np.sum(dt*q)
    return {name:float(y) for name,y in zip(('plate_W','screen_W','grid_W','grid_A'),totals)}


def harmonics(t,v,hz=1000.,count=10):
    """Integrate a linear voltage against a sinusoid over each irregular time step."""
    h=np.diff(t)
    center=t[:-1]+.5*h
    middle=.5*(v[:-1]+v[1:])
    half_change=np.diff(v)/2
    duration=t[-1]-t[0]
    out=[]
    for n in range(1,count+1):
        omega=2*np.pi*hz*n
        x=omega*.5*h
        derivative=(x*np.cos(x)-np.sin(x))/(x*x)
        small=abs(x)<1e-3
        z=x[small]
        derivative[small]=z*(-1/3+z*z*(1/30-z*z/840))
        coeff=np.sum(h*np.exp(-1j*omega*center)*(middle*np.sinc(x/np.pi)+1j*half_change*derivative))
        out.append(float((2*abs(coeff)/duration)**2/16))
    return out


def speaker(t,v):
    p=product(t,v,v/8)
    dc=float((np.trapezoid(v,t)/(t[-1]-t[0]))**2/8)
    spectrum=harmonics(t,v)
    fundamental=spectrum[0]
    raw=2*abs(np.trapezoid(v*np.exp(-2j*np.pi*1000*t),t)/(t[-1]-t[0]))
    ac=p['linear_product']-dc
    assert ac>sum(spectrum)-1e-9
    return dict(ac_W=ac,dc_W=dc,endpoint_W=p['endpoint'],direct_fundamental_W=float(raw**2/16),
                linear_fundamental_W=fundamental,linear_harmonics_W=spectrum,
                residual_ac_W=ac-sum(spectrum),THD_2_to_10_pct=100*(sum(spectrum[1:])/fundamental)**.5)


def check(capture,model,replay,profile):
    output=[]
    t=capture['time']
    for saved,cache in zip(replay['windows'],profile['windows']):
        end=saved['end_s']
        start=end-.1
        x=np.r_[start,t[(t>start)&(t<end)],end]
        cycle=speaker(x,np.interp(x,t,capture['v(speaker)']))
        assert abs(cycle['direct_fundamental_W']-cache['fundamental_W'])<1e-8
        assert abs(cycle['ac_W']-saved['load_ac_W'])<1e-9
        row=dict(end_s=end,speaker=cycle)
        for number,k in (('V5','a'),('V6','b')):
            e=signals(capture,k,x)
            original=saved[number]
            electrode=dict(plate=product(x,e.a,e.wire),screen=product(x,e.s,e.feed-e.steer),
                       steering=product(x,e.s,e.steer),grid_stopper=product(x,e.stopper*1500,e.stopper),
                       feed=product(x,e.feed*1874,e.feed))
            assert abs(electrode['screen']['endpoint']-original['screen_terminal_W'])<1e-10
            assert abs(electrode['plate']['endpoint']-cache[number]['plate_terminal_W'])<1e-10
            m3=recalculate(x,e,model,3)
            m5=recalculate(x,e,model,5)
            baseline=dict(plate_W=original['plate_conduction_W'],screen_W=original['screen_conduction_W'],
                          grid_W=original['grid_conduction_W'],grid_A=original['grid_mean_A'])
            row[number]=dict(products=electrode,gauss_3=m3,gauss_5=m5,
                change_5_minus_3={s:m5[s]-m3[s] for s in m3},
                change_5_minus_endpoint={s:m5[s]-baseline[s] for s in m3})
        output.append(row)
    return output
