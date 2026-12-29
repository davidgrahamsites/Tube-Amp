"""Transform native B1 outlines, mounting axes and plug projections into cabinet coordinates."""
from geometry import orientation, check_transform, transform, bounding, inside, spans

FLAT=[[1,0,0],[0,1,0],[0,0,1]]
BACK=[[-1,0,0],[0,0,-1],[0,-1,0]]


def frame(key, base, axes, data, outline=None):
    check_transform(axes)
    parts=data['parts'][key]['parts'] if key!='T05' else {}
    sites={ref:orientation(base, axes, v['origin'][:2]+[0]) for ref,v in parts.items()
           if 'MountingHole' in v['part']}
    plane=outline if outline is not None else data['profiles'][key]['outline_mm']
    drawing=[orientation(base,axes,xy+[0]) for xy in plane]
    assert drawing[0]==drawing[-1]
    return dict(origin=base, axes=axes, outline=drawing, sites=sites, thickness=data['fit']['thickness'])


def project(board, box):
    return transform(board['origin'],board['axes'],box)


def extent(rect,h):
    a,b,c,d=rect
    return [a,b,0,c,d,h]


def main(box, cfg, data):
    a,b,c,d,e,f=box
    assert spans(box)==[414,43,122]
    board=frame('main',[d-8,e-4.6,f-4],BACK,data)
    mat=data['main']
    wire,=[v for v in mat['wire_trials'] if all(v[k]==s for k,s in cfg.items())]
    assert len(wire['lines'])==24
    x,y,z=data['fit']['main']
    docks={}
    for ref,part in mat['group']['docks'].items():
        x1,y1,x2,y2=part['shape']
        if part['kind']=='MF4':
            xx,yy=zip(*(pt for k,line in wire['lines'].items() if k.startswith(ref+'.') for pt in line))
            x1,y1=min(x1,min(xx)-.925),min(y1,min(yy)-.925)
            x2,y2=max(x2,max(xx)+.925),max(y2,max(yy)+.925)
            cap=wire['cap_z']
        else:
            x1,y1,x2,y2=x1-7,y1-7,x2+7,y2+7
            cap=part['cap_z']+9
        docks[ref]=project(board,[x1-x,y1-y,0,x2-x,y2-y,cap-z])
    # Reserve 30.9 mm over the entire board. Bound the taller Micro-Fit turns individually.
    band=[a,e-35.5,c,d,e,f]
    assert all(inside(q,box) for q in docks.values())
    excess={ref:v for ref,v in docks.items() if not inside(v,band)}
    assert len(docks)==25 and len(excess)==8
    board.update(ports=docks, physical=[band]+list(excess.values()),bend=cfg,
                 wire_gap=wire['nearest'], tall=list(excess))
    return board


def power(box,data):
    x,y,z=box[:3]
    board=frame('power',[x,y,z+4.6],FLAT,data)
    d=data['power']
    local={}
    for ref,t in d['phoenix'].items():
        a,b,c,e=t['continuous_sweep']
        # Include a 7 mm turn parallel to the board and 9 mm above the plug.
        local[ref]=[a-7,b-7,0,c+7,e+7,30.9]
    for ref,t in d['jst'].items():
        local[ref]=extent(t['projection'], t['mated_height']+9)
    pc=d['J1109']
    native=data['parts']['power']['parts']
    # Use the union of the offset body, wire and board courtyard for the terminal.
    local['J1109']=bounding([extent(q,41)for q in [pc['body_xy'],pc['full_wire_xy'],native['J1109']['yard']]])
    assert set(local)==set(d['interfaces']) and len(local)==26
    ports={k:project(board,v) for k,v in local.items()}
    cans={}
    for ref in ['C29','C30']:
        x0,y0,x1,y1=native[ref]['yard']
        u,v=data['mxh']['parts'][ref]['board_xy']
        assert [u,v]==data['power_now']['parts'][ref]['pads'][0][2:4]
        assert max(abs(u-(x0+x1)/2),abs(v-(y0+y1)/2))<0.002
        cans[ref]=project(board,[u-11.5,v-11.5,0,u+11.5,v+11.5,38])
    film={ref:project(board,extent(native[ref]['yard'],41)) for ref in ['C12','C13','C25','C26']}
    # Bound the populated rear band separately. The control panel is above this band.
    # Match the step at local x=125. The second block includes its 2 mm ramp.
    # This clears the pocket behind the board without dropping J1107 or J1110.
    top=z+4.6+30.9
    low=[[x,y,z,x+125,box[4],top],[x+125,y,z,x+127,y+110,top],
         [x+127,y,z,x+248,y+108,top],[x+248,y,z,box[3],y+107,top]]
    assert all(any(inside(pt+pt,b) for b in low) for pt in board['outline'])
    assert all(not part['yard'] or part['yard'][2]<=125 or part['yard'][3]<=108
               for part in native.values())

    # Preserve the higher envelope across all films, the cans and J1109.
    # The right side already uses the 30.9 mm limit behind the tall parts.
    # Apply the same limit to the front as a hard constraint on this study.
    high=[x,y,z,278,94,z+4.6+41]
    assert inside(ports['J1109'],high)
    assert max(t[5] for t in ports.values() if t[3]>278)<=top
    assert max(t[3] for t in list(film.values())+list(cans.values()))<278
    assert all(inside(b,high) for b in list(film.values())+list(cans.values()))
    board.update(ports=ports, physical=low+[high]+list(ports.values()),cans=cans,film=film)
    return board


def reverb(box,data):
    assert spans(box)==[100,78,36]
    board=frame('reverb',[box[0],box[1],box[2]+4.6],FLAT,data)
    native=data['parts']['reverb']['parts']
    d=data['section']
    small,extra=d['short_side'],d['split_test']
    m=data['plug']['gmstb']
    seat=m['header_depth']+m['plug_axis']-d['nose']
    ports={}
    for ref,h in [('JR2',8.1),('JR3',8),('JR6',22),('JR7',8)]:
        ports[ref]=project(board,extent(native[ref]['yard'],h+9))
    for ref in ['JR1','JR5']:
        pads=native[ref]['pads']
        assert native[ref]['origin'][2]==180
        assert all(p[1]==66 for p in pads)
        xx=[p[0] for p in pads]
        # Both openings face the high-Y edge. Turn the wires back over the board.
        plug=[min(xx)-2.81,66-small-extra-7,max(xx)+2.81,66+15-small+extra]
        ports[ref]=project(board,extent(plug,seat+9))
    assert len(ports)==6 and all(inside(b,box) for b in ports.values())
    board.update(ports=ports,physical=[box])
    return board


def carrier(box,data):
    case=data['carrier']['mechanical']
    w,h=case['outline_mm']
    t=case['chamfer_mm']
    outline=[[t,0],[w-t,0],[w,t],[w,h-t],[w-t,h],[t,h],[0,h-t],[0,t],[t,0]]
    assert spans(box)[:2]==[w,h] and box[5]-box[2]>4.6+case['case_max_mm'][1]
    board=frame('T05',[box[0],box[1],box[2]+4.6],FLAT,data,outline)
    k=data['parts']['T05']
    assert k['limits']==[89.975,64.975,198.025,129.025]
    # The 0.05 mm edge stroke encloses the centerline. Use the centerline origin.
    u,v=[q+.025 for q in k['limits'][:2]]
    sites={}
    ports={}
    for ref,item in k['parts'].items():
        x,y=zip(*[(a-u,b-v) for a,b in item['pads']])
        if ref.startswith('H'):
            sites[ref]=orientation(board['origin'],FLAT,[x[0],y[0],0])
        else:
            assert ref.startswith('J') and len(x)==2 and 'SolderWire' in item['part']
            ports[ref]=project(board,[min(x)-1.1,min(y)-1.1,0,max(x)+1.1,max(y)+1.1,18])
    assert all(inside(q,box) for q in ports.values())
    board.update(physical=[box],ports=ports,sites=sites,board_hash=data['carrier']['board_sha256'])
    return board


def orient(local, box, key, data):
    """Use one rigid proper rotation for the outline, plug volumes and axes."""
    from itertools import permutations
    form={'T05':[108,64,26],'reverb':[100,78,36]}[key]
    order,=[perm for perm in permutations(range(3)) if [form[i] for i in perm]==spans(box)]
    base=list(box[:3])
    axes=[[float(i==j) for j in order] for i in range(3)]
    reverse=sum(i>j for i,j in zip(order,(order[1],order[2],order[0])))
    # A reflection would reverse the pin order. Turn local X over if required.
    if reverse==2:
        j=order.index(0)
        base[j]=box[j+3]
        axes[0][j]=-1.
    check_transform(axes)
    src=local([0,0,0]+form,data)
    def point(x):
        return orientation(base,axes,x)
    src.update(axes=axes, origin=point(src['origin']),outline=list(map(point,src['outline'])),
               ports={ref:transform(base,axes,b) for ref,b in src['ports'].items()},
               sites={ref:point(pt)for ref,pt in src['sites'].items()},physical=[box])
    assert all(inside(v,box) for v in src['ports'].values())
    return src


def build(boxes,cfg,data):
    assert data['fit']['thickness']+data['fit']['tail_below_board']==4.6
    pcb={'Main':main(boxes['Main'],cfg['bends'],data),'Power':power(boxes['Power'],data),
         'reverb':orient(reverb,boxes['reverb'],'reverb',data),
         'T05':orient(carrier,boxes['T05'],'T05',data)}
    assert [len(pcb[k]['sites']) for k in pcb]==[4,6,4,4]
    assert sum(len(b['ports']) for b in pcb.values())==64
    return pcb
