"""Use the accepted cabinet coordinate frame. Check P1 installation as a separate study."""
from definition import *
import copy,itertools
from shapely.geometry import Polygon,box as rect
sys.path.insert(0,str(COMPACT))
from sources import inputs
from assembly import arrange,independent,rotate,apart
from geometry import offset,grow,gap,wall,transform,bounding
import service
def load(s):return json.loads((DATA/(s+'.json')).read_text())
def tilt_box(t):
    # The same rigid transform is used for both the mesh viewer and these contact calculations.
    sn,cs=math.sin(SLOPE),math.cos(SLOPE)
    v=[]
    for y in (t[1],t[4]):
        for z in (t[2],t[5]):
            yy,zz=y-149,z-148
            v.append([149+cs*yy-sn*zz,148.2+sn*yy+cs*zz])
    return [t[0],min(y for y,z in v),min(z for y,z in v),t[3],max(y for y,z in v),max(z for y,z in v)]
def slices(t,step=5):
    z=t[2]
    while z<t[5]:
        yield tilt_box([t[0],t[1],z,t[3],t[4],min(z+step,t[5])])
        z+=step
def minimum(ds):return min(ds.items(),key=lambda item:item[1])
def bend_study(plan):
    main=plan['boards']['Main']
    omit=set(load('direct_identity')['removed'])
    all_docks=main['ports']
    assert omit.issubset(all_docks) and set(main['tall'])<=omit
    ports={k:t for k,t in all_docks.items()if k not in omit}
    assert len(ports)==16
    # Keep 25 mm for every body and the full original gauge at each remaining plug.
    solids=load('clearance')['sets']['main']['bodies']
    max_body=max((v['bounds'][5],ref)for ref,v in solids.items()if ref not in omit)
    max_tail=max((-v['bounds'][2]-1.6,ref)for ref,v in solids.items()if ref not in omit)
    trial=[26,118.4,148,440,149,270]
    # Record the actual body and PCB projection independently of the retained rectangular gauge.
    projection={}
    for k,s in solids.items():
        if k in omit:continue
        a,b,z,d,e,h=s['bounds']
        projection[k]=tilt_box(transform(main['origin'],main['axes'],[a,-e,z,d,-b,h]))
    projection['board']=tilt_box([34,144.4,148,432,146,266])
    out={k:v for k,v in projection.items()if any(v[i]<trial[i]-1e-7 or v[i+3]>trial[i+3]+1e-7 for i in range(3))}
    boxes=[trial]+[t for t in out.values()]
    split={k:list(slices(v))for k,v in ports.items()}
    boxes.extend(t for row in split.values()for t in row)
    k2=plan['pieces']['K2']
    straight={n:apart([offset(t,dy=-1.08)],k2)for n,t in ports.items()}
    exact={n:apart(row,k2)for n,row in split.items()}
    return boxes,dict(retained=sorted(ports),heights=max_body,tails=max_tail,extra=out,
        reserve=trial,slice=5,straight_k2=minimum(straight),sloped_k2=minimum(exact),angle=math.degrees(SLOPE),
        changed_axes={name:tilt_box(q*2)[:3]for name,q in main['sites'].items()})
def panel_geometry(plan,cfg):
    # Check the full outline at the two handle-side corner arcs, including the right chamfer.
    x,y,w,h=cfg['panel']['opening'];radius=31
    def rim(u,v):
        if v>=y+radius or x+radius<=u<=x+w-radius:return min(u-x,x+w-u,v-y,y+h-v)
        center=x+radius if u<x+radius else x+w-radius
        return min(y+h-v,radius-math.hypot(u-center,v-y-radius))
    board=[[X+a,Y+b]for a,b in EDGE]
    shafts,_,_=source()
    controls=design()
    assert all(math.dist(shafts[k],[X+p['xy'][0],Y+p['xy'][1]])<1e-6 for k,p in controls.items()if k in shafts)
    standoff=381-TOP-11.5
    edges={ref:rim(u,v)-13-.5 for ref,(u,v)in shafts.items()}
    closest=min((math.dist(a,b)-26-1,u,v)for (u,a),(v,b)in itertools.combinations(shafts.items(),2))
    # Use a square placement allowance in both axes. Arc/straight boundaries are convex.
    rim_p=min(rim(u+dx,v+dy)for u,v in board for dx,dy in itertools.product([-1,1],repeat=2))
    original_corner=rim(X+260-2,Y)
    pilot=cfg['panel']['pilot']['body']
    lampxy=rect(pilot[0]-2,pilot[1]-2,pilot[3]+2,pilot[4]+2)
    lamp=Polygon(board).distance(lampxy)
    # The pilot holder is captured in the panel. Check it against the socket and the board.
    pieces=plan['pieces']
    tails={};sweeps=[]
    for q in padlist(controls):
        if not q['ref'].startswith('RV'):continue
        u,v=X+q['xy'][0],Y+q['xy'][1]
        def tipbox(z):return [u-1.2,v-1.2,z,u+1.2,v+1.2,Z]
        cut=tipbox(Z-1.05);sweeps.append(cut)
        def closest_part(t):
            return minimum({n:apart([t],row)for n,row in pieces.items()if n!='controls'})
        tails[q['ref']+'.'+q['pin']]=dict(first=closest_part(tipbox(363.5-1.05)),
            stock=closest_part(tipbox(381-24.3)),trim=closest_part(cut))
    rows={k:min((v[k][1],name,v[k][0])for name,v in tails.items())for k in ('first','stock','trim')}
    count={k:sum(v[k][1]>=5-1e-7 for v in tails.values())for k in rows}
    # The rear 3-pin plug must come off before lifting this assembly.
    plugs=[]
    for k in ('J901','J902'):
        a,b,z,d,e,f=load('panel_fit')['bounds'][k]
        plugs.append([X+a,Y-e,TOP+z,X+d,Y-b,TOP+f])
    plug=[X+W-7,Y+35,359.50,X+W+23,Y+44,364.60]
    plug_test=minimum({n:apart([plug],row)for n,row in pieces.items()if n!='controls'})
    check=minimum({n:apart([plugs[0]],row)for n,row in pieces.items()if n!='controls'})
    return sweeps+plugs,dict(board_rim_mm=rim_p,old_corner=original_corner,shaft_count=len(shafts),knob_edge=minimum(edges),
        nearest_knobs=closest,case_to_board=standoff,pilot_to_pcb=lamp,panel_drill_approved=False,
        opening=[x,y,w,h],socket=plugs[0],reader=plugs[1],tails=tails,pins_above_limit=count,least_tail=rows,
        socket_neighbor=check,reader_space=plug,reader_neighbor=plug_test,reader_shell=wall(grow(plug),plan['size']),
        socket_shell=wall(grow(plugs[0]),plan['size']),header_shell=wall(grow(plugs[1]),plan['size']))
def tongue():
    x0=X+DX
    support=tilt_box([x0-BLADE/2-5,144.4,266,x0+BLADE/2+5,146,271])
    tall=tilt_box([x0-BLADE/2,144.4,271,x0+BLADE/2,146,266+RISE])
    tip=tilt_box([x0,145.2,266+RISE]*2)[:3]
    engage=tip[2]-(Z-LENGTH)
    dy=tip[1]-(Y+DY)
    offset_back=dy+math.tan(SLOPE)*engage
    width_needed=1.6/math.cos(SLOPE)+2*max(abs(dy),abs(offset_back))
    key_neighbor=2.54*1.5-NOTCH/2-.7
    return [support,tall],dict(support=support,tall=tall,tip=tip,inserted=engage,fore_aft=dy,
         bottom=8.38-engage,wipe=engage-4.06-2.65,opening=WINDOW,blade=BLADE,
         nominal_side=(WINDOW-BLADE)/2,thick_equivalent=width_needed,
         thickness_min=1.37,thickness_max=1.78,key_slot=NOTCH,key_trial=.86,
         key_gap_each=(NOTCH-.86)/2,margin_to_key=key_neighbor-2.5,
         key_end=NOTCH_DEPTH-engage,reverse_key_offset=2*KEY_OFFSET,
         independent_offset=2.,illustrated_guide=False)
def study():
    cfg=json.loads((COMPACT/'layout.json').read_text())
    plan=arrange(cfg,inputs())
    q=plan['pieces']
    baseline=independent(plan)
    before=list(q['T05'])
    main,description=bend_study(plan)
    q['Main']=main
    q['T05']=[offset(b,dz=-9)for b in before]
    added,panel=panel_geometry(plan,cfg)
    q['controls']=q['controls']+added
    old=apart(added[-2:-1],before)
    cavity=independent(plan)
    # The blade and its intended socket form a single interface. Check all other pairs.
    blade,mate=tongue()
    clearances={n:apart(blade,row)for n,row in q.items()if n not in ('Main','controls')}
    clearances['shell']=min(wall(grow(b),plan['size'])for b in blade)
    clearances['reader']=apart(blade,added[-1:])
    clearances['terminals']=apart(blade,added[:-2])
    clearances['panel laminate']=Z-1-blade[1][-1]-1
    # Local panel above the blade is mated. Its gap is explicit, not a free assembly pair.
    mating_gap=clearances.pop('panel laminate')
    q['Main']=q['Main']+blade
    driver=rotate(plan,cfg['speaker'])
    # Separate the strip vertically first. Only the socket overlaps the contact blade.
    lifts=service.translated(q['controls'],[[0,0,12]])
    travel=minimum({k:apart(lifts,values if k!='Main'else main)for k,values in q.items()if k!='controls'})
    installation=copy.deepcopy(plan)
    del installation['pieces']['controls']
    sequence=service.order(installation,cfg,driver['terminal_bound'])
    fail={k:v for k,v in cavity.items()if v<5-1e-6}
    result=dict(frame=load('direct_board')['frame'],board=description,controls=panel,engagement=mate,
          earlier=minimum(baseline),independent=minimum(cavity),checked=len(cavity),fails=fail,
          blade=minimum(clearances),blade_pairs=len(clearances),local_laminate=mating_gap,
          commissioning=False,original_carrier=before,carrier=q['T05'],unmoved=old,
          speaker=driver,disconnected_lift=travel,remaining_access=sequence,physical=False,release=False)
    return result
if __name__=='__main__':
    r=study()
    for k in ['independent','checked','fails','blade','local_laminate','unmoved','disconnected_lift']:print(k,str(r[k])[:163])
    print('main',str(r['board'])[:500])
    print('strip',{k:v for k,v in r['controls'].items()if k in ('board_rim_mm','old_corner','nearest_knobs','pilot_to_pcb','pins_above_limit','least_tail','socket_neighbor','reader_shell','socket_shell')})
    print('driver',r['speaker']['hits'],'blocked',str(r['remaining_access']['blocked'])[:325],len(r['remaining_access']['sequence']))
    d=json.dumps(r,indent=2,sort_keys=True)+'\n'
    f=DATA/'cabinet.json'
    if sys.argv[1:]==['--save']:f.write_text(d)
    if '--probe'not in sys.argv:assert f.read_text()==d
