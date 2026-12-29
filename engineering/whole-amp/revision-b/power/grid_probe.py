"""Calculate meter loading and a fixed-supply DC boundary. Never derive a trip setting from this test."""
from pathlib import Path
from itertools import product
from math import isclose
from scipy.optimize import brentq
import json

from grid_dc import E,solve,sha,read

METER=(1.e7,1.e8,2.5e8,1.e9)
SPAN=(219285.,223715.)
SAMPLE=-38.
ALLOW=.050


def observed(bus,ua,rg,rin):
    return (bus+ua*1.e-6*rg)/(1+rg/rin)


def infer(pin,bus,err_pin,err_bus,rgrid,rin):
    # One probe on the pin. The sensed common is an imposed potential.
    assert all(isinstance(v,(int,float)) and abs(v)<1.e10 for v in
               [pin,bus,err_pin,err_bus,*rgrid,*rin])
    assert err_pin>=0 and err_bus>=0 and 0<rgrid[0]<=rgrid[1] and 0<rin[0]<=rin[1]
    assert max(pin+err_pin,bus+err_bus)<0
    def edges(v,e):return v-e,v+e
    rows=[]
    for p,b,r,m in product(edges(pin,err_pin),edges(bus,err_bus),rgrid,rin):
        without=p*(1+r/m)
        ua=((p-b)/r+p/m)*1.e6
        rows.append((without,ua))
        assert isclose(p,observed(b,ua,r,m),abs_tol=1.e-10)
    volts,amps=zip(*rows)
    return dict(unloaded_pin_V=[min(volts),max(volts)],injection_uA=[min(amps),max(amps)])


def examples():
    cases=[]
    for i,m in product((0.,1.5,10.,20.),METER):
        p=observed(SAMPLE,i,221500.,m)
        clear=SAMPLE+i*221500.e-6
        v=infer(p,SAMPLE,ALLOW,ALLOW,SPAN,(m*.99,m*1.01))
        assert v['unloaded_pin_V'][0]<=clear<=v['unloaded_pin_V'][1]
        assert v['injection_uA'][0]<=i<=v['injection_uA'][1]
        cases.append(dict(bus_V=SAMPLE,uA=i,input_ohm=m,display_V=p,original_V=clear,
            error_from_probe_V=p-clear,uncorrected_uA=(p-SAMPLE)*1e6/221500.,**v))
    return cases


def limit():
    # The plate input is held at 480 V. These are sensitivity roots for stationary operation only.
    held=read(E/'bias-pickups.json')['example']
    max_grid=max(r['JP027_2_V'] for r in held)
    bounds=[]
    for r in (1726.,1874.):
        watts=lambda v:solve(480.,375.,v,0.,r)['plate_W']
        points=[watts(-40.+j*.1) for j in range(161)]
        assert all(a<b for a,b in zip(points,points[1:]))
        root=brentq(lambda x:watts(x)-25.,-40.,-24.)
        inject=1e6*(root-max_grid)/max(SPAN)
        near=solve(480.,375.,max_grid,inject,r,max(SPAN))
        assert 0<inject<20 and abs(near['plate_W']-25)<1e-8
        bounds.append(dict(source_V=max_grid,screen_ohm=r,pin_at_25W_V=root,
               injection_at_25W_uA=inject,screen_W=near['screen_W'],cathode_A=near['tube_A']))
    return bounds


def verify():
    d=read(E/'socket-dc.json')
    assert len(d['cases'])==10 and d['count']==240 and len(d['spice'])==40
    assert all(q['max_node_error_V']<1.e-4 for q in d['spice'])
    assert read(E/'socket-paths.json')['grid_return_ohm']==list(SPAN)
    corners=0
    for r,m,b,i in product(SPAN,METER,(-45.,-38.,-30.),(0.,1.5,10.,20.)):
        for f,x,y in product((.99,1.,1.01),(-ALLOW,0.,ALLOW),(-ALLOW,0.,ALLOW)):
            p=observed(b,i,r,f*m)
            new=infer(p+x,b+y,ALLOW,ALLOW,SPAN,(m*.99,m*1.01))
            assert new['injection_uA'][0]-1.e-8<=i<=new['injection_uA'][1]+1.e-8
            assert new['unloaded_pin_V'][0]-1.e-9<=b+i*1.e-6*r<=new['unloaded_pin_V'][1]+1.e-9
            corners+=1
    assert corners==2592
    minimum=max(SPAN)*(45/ALLOW-1)
    assert isclose(observed(-45.,0.,max(SPAN),minimum)+45.,ALLOW)
    return dict(release=False,hardware_verified=False,scope='Fixed common voltage and one DC meter. Two simultaneous readings with independent bounded errors. Excludes the effect of a second probe on the bias source. No AC, hot resistance, settling or change in leakage with voltage. No approval of instruments or measurements.',
        examples=examples(),fixed_supply=limit(),tested=corners,limit_V=ALLOW,min_R_at_45V_ohm=minimum,
        hashes={q.name:sha(q) for q in (Path(__file__),Path(__file__).with_name('grid_dc.py'),E/'socket-dc.json',
                  E/'socket-paths.json',E/'bias-pickups.json')})


if __name__=='__main__':
    x=verify()
    (E/'grid-probe.json').write_text(json.dumps(x,indent=1,allow_nan=False)+'\n')
    print(x['tested'],x['min_R_at_45V_ohm'],x['fixed_supply'])
    print([u['error_from_probe_V'] for u in x['examples'][:4]])
