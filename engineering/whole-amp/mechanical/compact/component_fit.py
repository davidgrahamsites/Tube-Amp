"""Test component drawings inside previously anonymous space claims."""
from itertools import combinations,product
from math import hypot,sqrt,sin,radians,cos
from geometry import block,inside,spans,grow,gap,orientation,transform,check_transform
from assembly import apart


def center(region,size):
    c=block([(a+b-d)/2 for a,b,d in zip(region[:3],region[3:],size)],size)
    assert inside(c,region),(region,size)
    return c


def valves(plan,data):
    # Use the maximum size to the base plus the socket and terminal height.
    # Do not add the pin length again. It inserts into the socket.
    src=data['cabinet']['socket_reference_envelopes']
    large,small=src['VTB8-ST'],src['VTB9-ST-2']
    assert large['mount_centres_mm']==40 and large['saddle_mm']==[50,34]
    assert small['mount_centres_mm'] is None
    out={}
    for n in range(1,7):
        big=n>=5
        k=f'V{n}' if big else ('V12' if n<=2 else 'V34')
        b=plan['boxes'][k]
        height=(large if big else small)['body_plus_terminal_stack_mm']
        diameter,body=(33.3,98) if big else (22,49.2)
        x,y,z=[(b[i]+b[i+3])/2 for i in range(3)]
        if not big:
            delta=16*(-1 if n%2 else 1)
            x,y=(x+delta,y) if k=='V12' else (x,y+delta)
        free=spans(b)[2]-body-height
        assert free>=6
        face=b[5]-height-free*.6
        glass=[x,y,face]
        xy=[x-diameter/2,y-diameter/2,face-body,x+diameter/2,y+diameter/2,face]
        assert inside(xy,b)
        out[f'V{n}']=dict(axis=glass,group=k,face_z=face,diameter=diameter,
                         body=body,socket_stack=height,extra=free,tail=free*.6,
                         height=height+body,glass=xy)
    # The ST-2 mounting pitch is unknown. Solve for the largest usable
    # pitch when the lugs are clocked diagonally at ±0.5 degree.
    radial_allowance=14-.25-3.5
    limit=2*radial_allowance/cos(radians(44.5))
    assert limit<28.8 and limit>28.5
    return dict(parts=out,noval_trial_deg=45,noval_limit=limit,
                octal_saddle=large['saddle_mm'],octal_pitch=40,retainer_trial_pitch=47,
                drill=False,installed_retainer=False,withdraw_tubes_on_bench=True)


def loose(plan):
    q=plan['boxes']
    # Use maximum dimensions when available. Keep unknown hardware outside the test.
    sizes={'L1':[25.4*(2.5+.063),25.4*(3.06+.063),25.4*(3.185+.125)],
           'T1':[96.85,115.85,117.4242],'OT':[79.38,100.33,97.16],
           'AUX':[54,88,88],'FX':[80,63,68],'conv':[40.6,25.4,10.2],
           'c1':[138.5,52,52],'c2':[52,52,138.5],
           'hd1':[47,36.5,36.5],'hd2':[47,36.5,36.5],
           'r151':[16.01,5.21,20.95+15.75],'r234':[10.46,4.8,15.5+14.3],
           'r605':[4.951,4.951,16.51],'c151':[32.3,18.2,33.1],
           **{k:[17,72.5,30] for k in ['S51','S52']},
           **{k:[30,17,72.5] for k in ['S53','S54']}}
    measured={}
    for k,size in sizes.items():
        margin=[a-b for a,b in zip(spans(q[k]),size)]
        assert min(margin)>=-1e-9,k
        measured[k]=dict(size=size,margin=margin,block=center(q[k],size))
    assert sizes['L1'][0]>64 and sizes['L1'][2]>83
    assert sizes['c151'][2]>32
    return dict(parts=measured,leads_qualified=False,tooling=False,
                old_193D_deficit=[sizes['L1'][0]-64,sizes['L1'][2]-83],
                old_C151_deficit=33.1-32)


def external_risks(plan,parts):
    q=plan['boxes']
    p=100/4.465
    power={'r151':p,'r234':4.765}
    results={}
    for k,loss in power.items():
        pkg=parts[k]['size']
        # Trial rear carrier stack. Gauge a low head and a separate interface.
        space=spans(q[k])[1]
        remaining=space-(2+.3+pkg[1]+2.5)
        assert remaining>=0
        results[k]=dict(peak_W=loss,max_K_W={str(air):(100-air)/loss for air in (55,70)},
                        depth_left=remaining,plate=2,interface=.3,head=2.5,thermal_ok=False)
    assert apart([q['c151']],[q['r151']])==7
    return dict(mount=results,damper_pair=7,R605_peak_W=1.52,heat_qualified=False)

def pilots(plan):
    # These are maximum space allocations for the support parts. A commercial
    # holder and a power resistor have not been qualified at these limits.
    region=[0,0,0,100,65,40]
    trial={'IRM':block([4,6,6],[46.7,26.4,22.5]),
           'fuse':block([5,40,6],[40,18,25]),
           **{f'R{n+1}':block([60+14*n,10,9],[8,44,8]) for n in range(3)}}
    assert all(inside(b,region)for b in trial.values())
    closest=min(gap(a,b) for a,b in combinations(trial.values(),2))
    assert closest>=6
    groups={}
    for k in ['A','B']:
        box=plan['boxes'][k]
        axes=[[0,1,0],[-1,0,0],[0,0,1]] if k=='A' else [[1,0,0],[0,1,0],[0,0,1]]
        check_transform(axes)
        pt=box[:3]
        if k=='A':
            pt[0]=box[3]
        globals_={name:transform(pt,axes,b) for name,b in trial.items()}
        assert all(inside(b,box)for b in globals_.values())
        groups[k]=globals_
    return dict(positions=groups,gap=closest,isolated=False,IRM_nominal=[45.7,25.4,21.5],
                fuse_mA=315,resistor_ohms=33,heat_bound_W=18.96,installed=False)


def check(plan,data):
    package=loose(plan)
    return dict(valves=valves(plan,data),body=package,pilots=pilots(plan),
                supports=external_risks(plan,package['parts']))
