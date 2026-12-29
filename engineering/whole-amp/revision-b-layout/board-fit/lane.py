"""Trial rear passage for four independent wires. No connector, insulation or bend approval."""
from math import pi,cos,sin,atan,hypot
from itertools import combinations
from scipy.spatial import cKDTree
import numpy as np
from shapely.geometry import box,LineString
from shapely.affinity import translate
from lid import physical,HARNESS
import native as n


def segment_count(length,step):
    return np.linspace(0.,1.,int(np.ceil(length/step))+1)


def route(x0,y,z,target_z,lead,step,*,bend_r=7.5,left=26.8,top=110.5875):
    # Initial tangent follows +X. Turn rearward (+Y) before C4.
    r=bend_r
    def arc(cx,cy,rad,a,b):
        return [(cx+rad*cos(a+(b-a)*t),cy+rad*sin(a+(b-a)*t))
             for t in segment_count(rad*abs(b-a),step)[1:]]
    def line(x,y,u,v):
        return [(x+(u-x)*t,y+(v-y)*t)for t in segment_count(hypot(u-x,v-y),step)[1:]]
    b=x0+lead+r
    path=[(x0,y)]+line(x0,y,x0+lead,y)+arc(x0+lead,y+r,r,-pi/2,0.)
    path+=line(b,y+r,b,68.)
    # Two tangent arcs reach the side passage without a sharp bend.
    dy=22.;dx=b-left
    radius=(dx**2+dy**2)/(4*dx)
    theta=2*atan(dx/dy)
    path+=arc(b-radius,68.,radius,0.,theta)
    path+=arc(left+radius,90.,radius,pi+theta,pi)
    # Route above Main behind J1009, then ahead of SK426.
    turn=7.2
    path+=line(left,90.,left,top-turn)
    path+=arc(left+turn,top-turn,turn,pi,pi/2)
    run=14.;drop=top-104.
    sr=.25*(run**2+drop**2)/drop
    phi=2*atan(drop/run)
    path+=line(left+turn,top,268.,top)
    path+=arc(268.,top-sr,sr,pi/2,pi/2-phi)
    path+=arc(268.+run,104.+sr,sr,1.5*pi-phi,1.5*pi)
    path+=line(282.,104.,325.,104.)
    xy=np.array(path)
    s=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(xy,axis=0),axis=1))]
    # Spread the four exits in Z over 22 mm of projected run.
    dz=target_z-z
    height=z+dz*.5*(1.-np.cos(pi*np.clip((s-lead)/22.,0.,1.)))
    # |curvature| <= sqrt(k_plan^2 + z''^2) when the independent variable is planar arc length.
    curve_radius=1/hypot(1/r,dz*pi*pi/(2*22**2))
    assert y+r<68 and y+22<90
    return np.column_stack((xy,height)),min(curve_radius,radius,turn,sr)


def obstacles(c):
    board=c['main']['parts']
    gates={k:translate(box(*t['yard']),*c['cfg']['main'][:2])for k,t in board.items()if t['yard']}
    for ref,p in c['pins'].items():
        if any(tag in board[ref]['name']for tag in ('GMSTBVA','G6_S','G2_S')):
            _,shape=physical(p,board[ref],extra=c['defs']['split_test'])
            gates[ref+' housing']=translate(shape,*c['cfg']['main'][:2])
    g=c['base']
    gates.update({k:box(*v)for k,v in g['tray']['blocks'].items()})
    gates['recess']=box(*g['tray']['pocket'])
    for k,v in g['support']['rows']['main'].items():gates['tab '+k]=box(*v['tab']['xy'])
    return gates


def screen(c,m,step=.12):
    record=n.read(HARNESS)
    pins=record['interfaces']
    assert pins['JR5']['far_ends'][:2]==['JM036.1','JM036.2'] and pins['JR5']['contacts'][2]=='-'
    assert pins['JR1']['far_ends']==['JM901.1','JM901.2']
    model=c['defs']['trial_wire']
    radius=model['diameter']/2
    trial=m['side'][str(model['bottom'])]
    plugs=trial['plugs']
    x0=plugs['JR1']['full_xy'][2]
    z0=model['bottom']+c['reverb']['parts']['JR1']['at'][1]+model['wire_lift']
    shapes=obstacles(c)
    lines={}
    result={}
    entries=('JR1.2','JR1.1','JR5.2','JR5.1')
    for i,key in enumerate(entries):
        ref,pin=key.split('.')
        y=plugs[ref]['pin_y'][pin]
        line,rmin=route(x0,y,z0,z0+(3-i)*3.,model['straight'],step)
        lines[key]=line
        two=LineString(line[:,:2])
        near=sorted((two.distance(obj)-radius,name)for name,obj in shapes.items())
        # Other upright parts in the vertical wire range. Keep the four mounts independently.
        side=[]
        for name,part in c['reverb']['parts'].items():
            if not part['yard']or name in ('JR1','JR5')or name.startswith('H'):continue
            a,b,d,e=part['yard']
            if e+model['bottom']<line[:,2].min()-radius:continue
            from orient import height
            _,h=height(name)
            side.append((two.distance(box(9.75,a+11,9.75+h,d+11))-radius,name))
        position=[x0,y,z0]
        result[key]=dict(near=near[:9],side=min(side),bend_lower_radius=rmin,
                  length_to_check_plane=np.linalg.norm(np.diff(line,axis=0),axis=1).sum(),
                  start=position,end=line[-1].tolist(),max_x_before_side_turn=line[line[:,1]<=68,0].max(),
                  nearest_main_c4=two.distance(shapes['C4'])-radius)
    separation=[]
    for a,b in combinations(entries,2):
        ab=cKDTree(lines[a]).query(lines[b])[0].min()
        # Each planar sample spacing <= step. The half-cosine bounds dz/ds by 9*pi/44.
        lower=ab-step*hypot(1.,9*pi/44)-2*radius
        separation.append([float(lower),a,b])
    candidates=sorted((r['near'][0][0],k,r['near'][0][1])for k,r in result.items())
    key=entries[0]
    rear=lines[key]
    # Keep the full side-to-rear turn. A double row uses an extra 1.1 on each side.
    subset=rear[np.flatnonzero(rear[:,1]>=89.99)[0]:,:2]
    rear_path=LineString(subset)
    rear_clear=min((rear_path.distance(ob)-radius,k)for k,ob in shapes.items())
    assert all(abs(float(q[-1][0])-325.)<1.e-7 for q in lines.values())
    return dict(rows=result,step=step,min_surface_gap_bound=min(separation),
             maximum_chord_sag=step**2/(8*7.19),minimum_lane_radius=min(r['bend_lower_radius']for r in result.values()),
             projected_minimum=candidates[0],rear_minimum=rear_clear,
             rear_pair_rows=rear_clear[0]-1.10,roof=83.-rear[:,2].max()-radius,
             lowest_above_main=z0-64.40-radius,exposed_length_upto_termination_unknown=True),lines
