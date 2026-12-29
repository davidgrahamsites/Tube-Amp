"""Assemble independent fit gauges. Keep test limits separate from layout coordinates."""
from itertools import combinations, product
from math import dist, sin, radians
from geometry import spans, wall, gap, grow, block, closest, inside
import circuit_boards
import speaker


def panel(s, inputs):
    p=inputs['panels']['grid']['0-4']['best']
    c=s['panel']
    assert [p['parameters'][k] for k in ('step','gap','angle')]==[c['pitch'],c['separation'],c['angle']]
    x,y,w,d=c['opening']
    assert (w,d)==(307,53)
    points={ref:[x+a,y+b] for ref,(a,b) in p['pos'].items()}
    assert len(points)==10 and min(p['limits_mm'].values())>0
    limits={k:round(v,6) for k,v in p['limits_mm'].items()}
    return dict(shafts=points,gaps=limits,plate_z=[381,383],shaft_side='Rear operator trial')


def inventory(q, inputs):
    old=inputs['old_lower']['parts']
    for k,a in [('T1','T1'),('OT','OT'),('AUX','AUX'),('FX','Mable'),
                ('c1','canLow'),('c2','canHigh'),('ac','ac'),('line','branch')]:
        assert all(x+1e-6>=y for x,y in zip(sorted(spans(q[k])),sorted(spans(old[a])))),k
    assert q['T1'][2]==8 and q['T1'][5]-q['T1'][2]>=117.4242
    assert all(x>=y for x,y in zip(spans(q['L1']),[65.1002,79.3242,84.074]))
    actual=inputs['cabinet']['tank_received']['mechanical_measurements']
    assert [actual[k] for k in ('T1_max_length_mm','T2_max_width_mm','T3_max_height_mm')]==[149.5,60,36.5]
    assert spans(q['tank'])==[150,100,37]
    assert spans(q['LRS'])==[104,141,45]
    assert all(sorted(spans(q[k]))==[34,76,80] for k in ('fu1','fu2'))
    assert all(sorted(spans(q[k]))==[40,65,100] for k in ('A','B'))
    # Shape can change only for functions without a selected board.
    from math import prod
    for k,volume in dict(proof=28*55*90,heat=60*85*21,PWR=100*55*29,
                         expbrd=55*22*40,**{f'p{i}':52*35*22 for i in range(1,5)}).items():
        assert prod(spans(q[k]))>=volume,(k,spans(q[k]))
    assert all(sorted(spans(q[k]))==[46,63,68] for k in ('K1','K2'))
    assert all(sorted(spans(q[k]))==[38,38,57] for k in ('hd1','hd2'))
    assert all(sorted(spans(q[k]))==[20,30,82] for k in ('S51','S52','S53','S54'))
    assert all(sorted(spans(q[k])[:2])==[39,51] and spans(q[k])[2]==127 for k in ('V5','V6'))
    assert all(sorted(spans(q[k])[:2])==[28,60] and spans(q[k])[2]==80 for k in ('V12','V34'))
    assert all(sorted(spans(q[f'kt{i}']))==[15,20,62] for i in range(1,4))
    assert all(sorted(spans(q[f'rh{i}']))==[11,19,39] for i in range(1,6))
    assert inputs['chassis']['sink_height']==75
    assert spans(q['fins'])==[146,17,75]
    assert q['Power'][2]==320.125 and q['Power'][3]-q['Power'][0]==398
    assert q['controls']==[80,102,363.5,387,155,383]


def arrange(cfg, data):
    assert cfg['release'] is cfg['hardware'] is False
    assert [cfg[k] for k in ('gap','placement_allowance','axis_allowance')]==[5,1,3]
    q={k:v['bounds'] for k,v in cfg['assemblies'].items()}
    assert len(q)==71 and all(min(spans(v))>0 for v in q.values())
    inventory(q,data)
    boards=circuit_boards.build(q,cfg,data)
    pieces={k:boards[k]['physical'] if k in boards else [b] for k,b in q.items()}
    assert cfg['bottom_rear_limit']==data['size'][1]==155
    assert cfg['power_low_from']==278
    assert spans(q['heat'])==cfg['control_study']['controller_space']
    assert len(cfg['panel_parts'])==13
    pieces['controls'].append(cfg['panel']['pilot']['body'])
    pieces['LRS']=[cfg['lrs_control']]+cfg['lrs_guard']
    assert all(inside(b,q['LRS']) for b in pieces['LRS'])
    # The two sinks belong to Power. Test the real stepped edge in top_checks.
    return dict(boxes=q,boards=boards,pieces=pieces,panel=panel(cfg,data),size=data['size'],rails=cfg['rails'],rear=cfg['bottom_rear_limit'],
                upper=cfg['upper_limit_start'],face=cfg['panel_parts'])


def apart(a,b,extra=1):
    return min(gap(grow(p,extra),grow(q,extra)) for p,q in product(a,b))


def independent(plan,extra=1):
    groups=plan['pieces']
    gaps={a+'/'+b:apart(groups[a],groups[b],extra) for a,b in combinations(groups,2)
          if {a,b}!={'Power','fins'}}
    assert len(gaps)==len(groups)*(len(groups)-1)//2-1
    for k,v in groups.items():
        if k=='controls':
            continue  # Its face is fixed to the opening. Use its own panel limits.
        limits=list(plan['size'])
        if all(b[5]+extra+5<=plan['upper'] for b in v):
            limits[1]=plan['rear']
        gaps[k+'/shell']=min(wall(grow(b,extra),limits) for b in v)
        for i,side in enumerate(plan['rails']):
            gaps[f'{k}/rail{i+1}']=min(gap(grow(b,extra),side) for b in v)
    return gaps


def boxes(plan):
    return {f'{key}.{i}':b for key,row in plan['pieces'].items() for i,b in enumerate(row)}


def rotate(plan,spec):
    all_boxes=boxes(plan)
    # Bound continuous angular error by the largest chord at the farthest point.
    # Moving each projected face out by this much also covers interior angles.
    from math import hypot
    from geometry import driver
    deg=spec['angular_error_deg']
    movement=2*sin(radians(deg/2))
    space=spec.get('terminals',dict(radii=[60,102],half_width=19))
    terminal_extra=movement*hypot(space['radii'][1],space['half_width'])
    screw_extra=movement*spec.get('bolt_radius',122.5)
    i=spec['terminal_index']
    fixed=speaker.evaluate(all_boxes,spec)
    for k,b in all_boxes.items():
        for name,(axis,step) in speaker.fixings(spec).items():
            if name.startswith('Driver '):
                fixed[k+'/'+name]=driver(grow(b),axis,step,3+screw_extra)
    term=speaker.terminal_gaps(all_boxes,spec,i)
    # The AABB grows by the chord in X and Z. Use exact axial separation in Y.
    raw=speaker.terminals(spec,i)
    bound=[v+(-1 if j<3 else 1)*(3+terminal_extra) if j%3!=1 else v for j,v in enumerate(raw)]
    changed={k:gap(grow(b),bound)for k,b in all_boxes.items()}
    baseline={str(k):closest(speaker.terminal_gaps(all_boxes,dict(spec,mount_offset_deg=22.5),k))
              for k in range(8)}
    return dict(count=len(fixed),min_driver=closest(fixed),terminal=raw,terminal_bound=bound,
                min_lead=closest(term),min_lead_allowance=closest(changed),min_fastener=closest(
                {k:v for k,v in fixed.items() if '/Driver ' in k or '/Cabinet ' in k}),
                chord_screw=screw_extra,chord_lead=terminal_extra,baseline=baseline,
                hits={k:v for k,v in (fixed|changed).items() if v<5-1e-7})
