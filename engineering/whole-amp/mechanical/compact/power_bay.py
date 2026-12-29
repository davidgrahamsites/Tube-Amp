"""Check the LRS-75-24 and the separate AC bay against their own drawings."""
from itertools import product,combinations
from math import dist,cos,pi
from geometry import block,gap,grow,inside,spans,closest,driver,flat_clearance
from assembly import apart
from speaker import steps

PRIMARY='T1 OT AUX FX L1 A B ac line branch T05 V5 V6 V12 V34 proof fins Power K1 K2 conv S51 S52 S53 S54 r151 r234 rh1 rh2 rh3 rh4 rh5 kt2 kt3 ballast'.split()
AUXILIARY='heat p1 p2 p3 p4 PWR expbrd r605 kt1'.split()
STACK='c1 c2 hd1 hd2 fu1 fu2 reverb c151'.split()


def case(cfg,data):
    s=data['supply']['drawings']['LRS-75-24']
    assert s['case']=='240A' and s['base_M3']['x']==[20.5,75.5]
    assert s['base_M3']['L']==3 and s['base_row']==45.5
    u,v,h=s['nominal']
    assert (u,v,h,s['tolerance'])==(99,97,30,1)
    x,y,z,a,b,c=cfg['lrs_control']
    assert (a-x,b-y,c-z)==(v+1,u+1,h+1) and z==8
    # Rigid clockwise turn looking down. +U moves toward the baffle.
    # +V moves to the right. Preserve the rear terminal and left edge datums.
    face=b
    base=[[x+s['base_row'],face-i,z] for i in s['base_M3']['x']]
    assert dist(*base)==55
    engagement=[round(l-t-w,4) for l,t,w in product((4.8,5.2),(1.9,2.1),(.4,.6))]
    assert [min(engagement),max(engagement)]==data['old_lower']['install']['M3_engagement']
    assert max(engagement)<=s['base_M3']['L']
    depth=[guard[4]-face-2 for guard in reversed(cfg['lrs_guard'])]
    guard=cfg['lrs_guard'][0]
    assert depth==[39,21] and guard[5]-c-2==10
    return dict(nominal=[x,face-u,z,x+v,face,z+h],maximum=cfg['lrs_control'],
                base_axes=base,base_pitch=dist(*base),engagement=sorted(engagement),
                max_penetration=s['base_M3']['L'],base_tool_authorized=False,
                guarded_rear=depth,guarded_top=guard[5]-c-2,
                guard_end_x=cfg['lrs_guard'][1][3],terminal_assignment_proved=False)


def projections(cfg,plan):
    s=cfg['lrs_control']
    def intersect(b):
        return max(0,min(b[3],s[3])-max(b[0],s[0]))*max(0,min(b[4],s[4])-max(b[1],s[1]))
    area=(s[3]-s[0])*(s[4]-s[1])
    def scan(limit):
        # Union projection over the horizontal cover. Count every point once.
        hits=[(k,b)for k,v in plan['pieces'].items()for b in v if k!='LRS' and
              b[2]>s[5] and b[2]-s[5]-2<=limit and intersect(b)]
        def edges(i):
            return sorted(set([s[i],s[i+3]]+[b[j]for _,b in hits for j in (i,i+3)
                                                if s[i]<b[j]<s[i+3]]))
        xx,yy=edges(0),edges(1)
        total=sum((x1-x0)*(y1-y0) for x0,x1 in zip(xx,xx[1:])for y0,y1 in zip(yy,yy[1:])
                  if any(b[0]<=x0 and b[3]>=x1 and b[1]<=y0 and b[4]>=y1 for _,b in hits))
        return dict(area=total,fraction=total/area,groups=sorted(set(k for k,b in hits)))
    return dict(area=area,terminal_guard_fraction=intersect(cfg['lrs_guard'][0])/area,
                overhead={str(i):scan(i)for i in [19,20,25,50]},airflow_proved=False)


def sources(cfg,plan):
    s=cfg['lrs_control']
    gaps={k:apart([s],v)for k,v in plan['pieces'].items() if k!='LRS'}
    assert min(gaps[k]for k in PRIMARY)>=150-1e-6
    assert min(gaps[k]for k in AUXILIARY)>=100-1e-6
    assert min(gaps[k]for k in STACK)>=20-1e-6
    motor=steps(cfg['speaker'])[-1]
    return dict(all=gaps,primary={k:gaps[k]for k in PRIMARY},
                provisional={k:gaps[k]for k in AUXILIARY},overhead={k:gaps[k]for k in STACK},
                motor=driver(grow(s),cfg['speaker']['axis'],motor,3),
                driver=flat_clearance(grow(s),cfg['speaker']['axis'],steps(cfg['speaker']),3)[0],
                secondary_under_150=[k for k in AUXILIARY if gaps[k]<150],
                other_under_100=[k for k in gaps if gaps[k]<100],heat_qualified=False)


def access(cfg,plan,moves):
    # Same 90 mm gauge as the original terminal check. Enlarge it to span the edge.
    x,y,z,a,b,c=cfg['lrs_control']
    gauge=[x-1,b-13,c,a+1,b,c+90]
    clearance={k:apart([gauge],v)for k,v in plan['pieces'].items()if k!='LRS'}
    first=[k for k,v in clearance.items() if v<5]
    previous=[]
    for row in moves['sequence']:
        if row['key']=='LRS':
            break
        previous.append(row['key'])
    # Off-frame service is always required if a gauge cannot enter in place.
    return dict(terminal_tool=gauge,remove_to_reach=first,
                min_remaining=closest({k:v for k,v in clearance.items()if k not in first}),
                available_before_pull=set(first)<=set(previous),qualified_in_place=False)


def resistors(box):
    dims=spans(box)
    assert sorted(dims)==[36,50,78]
    parts=[]
    for a,b in product((-10,10),(-7,7)):
        center={50:25+a,36:18+b,78:39}
        extent={50:8,36:8,78:44}
        parts.append(block([box[i]+center[d]-extent[d]/2 for i,d in enumerate(dims)],
                           [extent[d] for d in dims]))
    air=min(gap(a,b)for a,b in combinations(parts,2))
    wall=min(min(abs(x-y)for x,y in zip(q,box))for q in parts)
    assert all(inside(p,box)for p in parts) and (air,wall)==(6,7)
    return dict(bodies=parts,air=air,wall=wall,bend_to_end=(78-52)/2,
                long_axis='XYZ'[dims.index(78)],mounting_qualified=False)


def check(cfg,plan,data,moves):
    return dict(case=case(cfg,data),air=projections(cfg,plan),heat=sources(cfg,plan),
                service=access(cfg,plan,moves),ac=resistors(plan['boxes']['ac']))
