"""Build grouped T05-G routing jobs. Preserve the hand-drawn power and filter traces."""
from collections import defaultdict
import sys,json,subprocess
from board_model_g import Layout,READ,Path,W,H,HERE,pads
sys.path.insert(0,str(HERE.parents[1]/'revision-b-layout/routing'))
from joins import junctions
LAYERS=(0,2,5,7)
PRIORITY=('LINP LINN PRE_LINP PRE_LINN MUTE MODE_BD SDZ FAULTZ RAW PARK LED3 PLAY_S '
          'F_S REF_RUN RUN_S SD_S REF R2 R1 EN SINK G8 DISCHARGE_RELEASE').split()
PLANES=('GND','VA','V3','VP')
KEEP={
    'GND':{'U2','C12','C17','C18','C19','C20','C22','C23','C25','C26',
           'R7','U1','C122','C3','TP3','U5','C30','C31','C32','C33','C34'},
    'VA':{'U1','C3'},
    'V3':{'U23'},
    'VP':{'U2','C19','C20','C22','C23','C25','C26','C31','C32','U5'}}
MANUAL={
    'EQ_OUT':['TP2.1','C4.2','C5.2','C6.2','U1.2','C10.1'],
    'EQMID':['TP1.1','C7.2','C8.2','U1.6','U1.7','R4.2'],
    'MID_RAW':['R17.1','R1.2'],
    'RAW':['U5.5','C30.1'],
    'AC_P':['C10.2'],
    'MUTE':['U2.12'],
    'FAULTZ':['U2.3'],
    'AC_N':['C11.2']}
EARLY='LINP LINN PRE_LINP PRE_LINN ACIN AC_N AC_P MID_RAW EQMID EQ_OUT BIAS_ON PARK SDZ FAULTZ MODE_BD MUTE ISET IOUT RAW CHARGE'.split()


def physical(lp,base):
    blocks=[]
    pins=defaultdict(list)
    ids={name:i+1 for i,name in enumerate(sorted(lp.net))}
    for r,pos in base['positions'].items():
        for i,x,y,w,h,rad,dx,dy in pads(pos,lp.shapes[r]):
            name=lp.rows[r]['pins'].get(i)
            key=r+'.'+i
            mask=15 if dx else (1 if len(pos)==3 else 8)
            if r[0]=='H':
                blocks.append((x,y,x,y,0,0,3.6,15,-1,0,3))
                continue
            blocks.append((x,y,x,y,max(w/2-rad,0.),max(h/2-rad,0.),rad,mask,ids.get(name,-1),0,0))
            if not name or name in base['locked'] or key in MANUAL.get(name,[]):continue
            if name in PLANES and (r in KEEP[name] or dx):continue
            if name=='V3' and r in {'U13','U14','U15','U16','U23','U24','U25'} and i=='6':continue
            if key in base['ends']:
                u,v=base['ends'][key]
                pins[name].append((u,v,.60,.60,.30,15,key))
            else:pins[name].append((x,y,w,h,rad,mask,key))
    for n,x,y,diam,h in base['vias']:blocks.append((x,y,x,y,0,0,diam/2,15,ids[n],0,5))
    for n,layer,w,a,b in base['tracks']:
        blocks.append((*a,*b,0,0,w/2,1<<LAYERS.index(layer),ids[n],0,1))
    # Keep control wiring and its drill barrels away from the switching legs and thermal relief.
    blocks.append((70.,32.85,101.5,32.85,0.,10.25,0.,15,-1,0,1))
    blocks.append((61.9,32,66.1,32,0,5.65,0.,15,-1,0,1))
    return ids,blocks,pins


def preference(pair):
    name,points=pair
    xs,ys=zip(*[(p[0],p[1])for p in points])
    span=max(xs)-min(xs)+max(ys)-min(ys)
    order=EARLY.index(name)if name in EARLY else 100
    return order,span,name


def plan(lp,base,fan,step,first=()):
    ids,blocks,pins=physical(lp,base)
    grouped=[]
    if fan:
        for name in PLANES:
            buckets=defaultdict(list)
            for p in pins[name]:
                r=p[-1].split('.')[0]
                width=.35 if r.startswith('C') else .28 if r.startswith('R') else .22
                buckets[width].append(p)
            for width,group in sorted(buckets.items()):
                grouped.append((name,width,group))
    else:
        for name,group in sorted(pins.items(),key=lambda q: (first.index(q[0])if q[0]in first else 999,preference(q))):
            if name in PLANES:continue
            assert len(group)>1,(name,group)
            width=.36 if name in ('RAW','CHARGE')else .24 if name in EARLY else .2
            group.sort(key=lambda q: (q[-1].split('.')[0]not in ('U1','U2','J2','U11','U10'),q[-1]))
            if len(group)==2 and group[0][5]==15 and group[1][5]!=15:group.reverse()
            grouped.append((name,width,group))
    tasks=[(W,H,step,4,1,0,len(blocks),len(grouped),-1,.60,2.75,185000),(.20,.20),*blocks]
    for name,w,group in grouped:
        tasks.append((ids[name],name,w,0,1.,len(group),9 if fan else 15,int(fan)))
        tasks.extend(group)
    return '\n'.join(' '.join(map(str,r))for r in tasks)+'\n'


def validate_drills(lp,base):
    # Permit only the defined U2 heat grid inside its paddle. Avoid all other exposed lands.
    from math import hypot
    cross=[]
    vs=base['vias']
    for i,(n,x,y,diam,drill)in enumerate(vs):
        for m,u,v,D,d in vs[:i]:
            g=hypot(x-u,y-v)
            assert g>=.25+(drill+d)/2-1.e-6,(n,x,y,m,u,v,g)
            if n!=m:assert g>=.20+(diam+D)/2-1.e-6,(n,x,y,m,u,v,g)
    for r,pos in base['positions'].items():
        for k,x,y,w,h,rad,dx,dy in pads(pos,lp.shapes[r]):
            for j,(m,u,v,D,d)in enumerate(vs):
                if r=='U2'and k=='33'and j<32:continue
                if abs(x-u)>w/2+.8 or abs(y-v)>h/2+.8:continue
                gap=hypot(max(0,abs(u-x)-w/2+rad),max(0,abs(v-y)-h/2+rad))-rad-D/2
                if gap<.09999:cross.append((r,k,m,u,v,round(gap,4)))
    print('routes_g.py via-to-land gaps below 0.1 mm',len(cross),cross[:14],flush=True)
    return cross


def solve(root,fan,step,first=()):
    lp=Layout(root)
    base=READ(root/('fixed.json'if fan else 'fan.json'))
    inp=plan(lp,base,fan,step,first)
    result=subprocess.run([str(root/'route_g')],input=inp,text=True,capture_output=True)
    if result.returncode:raise RuntimeError(result.stderr[-300:])
    trial='fan'if fan else 'routed'
    lines=[]
    fail=[]
    for line in result.stdout.splitlines():
        kind,name,*z=line.split()
        if kind=='X':fail.append([name,*z])
        elif kind=='V':
            via=[name,*map(float,z),.6,.3]
            if via not in base['vias']:base['vias'].append(via)
        elif kind=='T':
            i,x,y,u,v,w=map(float,z)
            lines.append([name,LAYERS[int(i)],x,y,u,v,w])
        else:raise ValueError(line)
    for n,i,x,y,u,v,w in junctions(lines,base['vias']):
        base['tracks'].append([n,i,w,[x,y],[u,v]])
    if not fan:
        from finish_g import prune
        prune(base)
    base[trial+'_close']=validate_drills(lp,base)
    base[trial+'_misses']=fail
    base[trial+'_grid_mm']=step
    base[trial+'_priority']=first
    (root/(trial+'.json')).write_text(json.dumps(base,indent=1)+'\n')
    print('routes_g.py',trial,len(base['tracks']),'tracks',len(base['vias']),'vias',len(fail),'misses',fail[:20],flush=True)
    return fail


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1]).resolve()
    assert root.name=='carrier-g'
    opt=sys.argv[2]if len(sys.argv)>2 else 'both'
    if opt in ('fan','both'):solve(root,True,.075)
    if opt in ('route','both'):solve(root,False,.1,sys.argv[3:] or PRIORITY)
