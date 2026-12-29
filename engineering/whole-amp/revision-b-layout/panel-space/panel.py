"""Project the provisional ten controls over the mated board. Preserve both operator directions."""
from envelopes import *
from math import hypot

STUDY=E/'panel.json'
XOFF=(46.5,66.5,86.5)
YOFF=range(2,61)
DEPTHS=(11.5,17.5)
FACES=('front','rear')


def frames(study,x0,y0,side):
    assert side in FACES
    # X and Y point right and toward the rear of the tray. Rotate the upper-left view as a unit.
    w,h=study['screen_frame_mm']
    d=study['pot_body_diameter_mm']/2
    far=study['pot_lug_reach_from_shaft_mm']+study['wire_extension_study_mm']
    assert d==12 and far==24.8
    boxes={}
    for row in study['controls']:
        x,y=row['xy_mm']
        if side=='front':y=h-y
        else:x=w-x
        x+=x0
        y+=y0
        corners=(x-d,y-d,x+far,y+d)if side=='front'else (x-far,y-d,x+d,y+d)
        boxes[row['reference']]=dict(x=x,y=y,rect=corners)
    separation=min(hypot(a['x']-b['x'],a['y']-b['y'])for a,b in combinations(boxes.values(),2))
    assert separation>study['knob_swept_diameter_mm']
    return boxes


def obstacles(data,test,cfg):
    group=data['group']
    defs=read(cap.SOCKET)['trial_wire']
    out={}
    for ref,part in group['docks'].items():
        if part['kind']=='MF4':
            # The full bend is above the housing. Include the vertical leads in the projection.
            centers=[p for k,v in test['lines'].items()if k.split('.')[0]==ref for p in v]
            xs,ys=zip(*centers)
            r=read(mf.SRC)['terminal']['max_OD']/2
            bounds=box(min(xs)-r,min(ys)-r,max(xs)+r,max(ys)+r)
            x=box(*part['shape']).union(bounds)
            out[ref]=(test['cap_z'],x.bounds)
        else:
            # Bound any exit direction of the imposed 6 mm turn. Do not infer a wire path.
            size=defs['diameter']/2
            extra=defs['radius']+size
            out[ref]=(q(part['cap_z']+defs['straight']+extra),box(*part['shape']).buffer(extra).bounds)
    return out


def collision(pairs,obs):
    hits=[]
    for name,v in pairs.items():
        x,y,X,Y=v['rect']
        for k,(z,(a,b,c,d))in obs.items():
            if x<=c and X>=a and y<=d and Y>=b:hits.append((z,k,name))
    return sorted(hits,reverse=True)


def report(data):
    study,cfg,shell=frame()
    assert shell['wall']+cfg['top_reserve']==4
    assert study['pot_body_depth_mm']==DEPTHS[0]
    tray=read(TRAY)['tray']
    allowed=Polygon(tray['inside'])
    assert all(allowed.covers(box(x,y,x+307,y+53))for x in XOFF for y in YOFF)
    frameset=[(x,y,side,frames(study,x,y,side)) for side in FACES for x in XOFF for y in YOFF]
    rows=[]
    for case in data['wire_trials']:
        if case['straight']!=2.:continue
        obs=obstacles(data,case,cfg)
        shell_min=max(t[0]for t in obs.values())+4.
        for x,y,side,pots in frameset:
            hits=collision(pots,obs)
            high,ref,pot=hits[0]if hits else (0,None,None)
            minima=[q(max(shell_min,high+d+4.)) for d in DEPTHS]
            rows.append([case['radius'],case['sign'],x,y,side,case['wall'][0],len(hits),ref,pot,*minima])
    return dict(columns=['radius','sign','x','y','operator','front_clear','hits','plug','control',
        'height_11_5','height_17_5'],rows=rows,mating=sha(OUT),code=sha(Path(__file__)),
        depths=DEPTHS,x=XOFF,y=[min(YOFF),max(YOFF)],units='mm',**HOLD)


if __name__=='__main__':
    assert __debug__
    data=read(OUT)
    assert data['board']==sha(ROOT/'main/Main_B.kicad_pcb')
    assert all(sha(n.W.parent/f)==h for f,h in data['source'].items())
    r=report(data)
    assert len(r['rows'])==2124
    write(STUDY,r)
    for radius in [6,9,12]:
        for sign in [-1,1]:
            subset=[k for k in r['rows']if k[:2]==[radius,sign]and k[2]==66.5]
            print(radius,sign,'wall',subset[0][5],'range',[(min(v[j]for v in subset),max(v[j]for v in subset))for j in (-2,-1)],
                 'both under 112',sum(v[-1]<=112 and v[5]>=0 for v in subset),flush=True)
