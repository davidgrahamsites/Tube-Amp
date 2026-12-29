"""Place passives near their source, keep the bridge loops clear, and measure the detours."""
from collections import defaultdict,Counter
from math import hypot,ceil
import sys,json,math
import numpy as np
from escape_g import lower_clearance
from board_model_g import Layout,pads,box,W,H,HERE,Path,READ

# Group by the device that consumes the signal. X and Y are placement priorities, in mm.
GROUPS=[
 ('CP_LINP CP_LINN RB_LINP RB_LINN',55,33,'U2',1),
 ('R8 R16 R11 R12 R12X R9',58,24,'U2',2),
 ('R14 R15 R15X',59,37,'U2',2),
 ('RB_AC_P RB_AC_N RPARKA RPARKB RPKA RPKB',48,33,'R18',3),
 ('RAC REQO REQM',26,31,'U1',3),
 ('RSH RSHD',38,44,'Q2',2),
 ('D2 RAAA RAAB RABA RABB RACA RACB',45,59,'D2',5),
 ('CI12 CO12A CO12B CO12C RF12 RB12A RB12B',6,14,'U12',2),
 ('CS11A CS11B RH11SA RH11SB RZ11S RH11PA RH11PB RZ11P',52,18,'U11',3),
 ('RV11 RV11A RV11B RZ11 RH11F RZ11F',55,15,'U11',3),
 ('RH11TA RH11TB RH11TC RH11TD RZ11T RH11X RH11Y RZ11X',62,16,'U11',4),
 ('RQ9 RPQ9A RPQ9B',47,19,'Q9',3),
 ('RQ10 RPQ10A RPQ10B',46,5,'Q10',3),
 ('RS10A RS10B RS10C RS10D RO10A RO10B',38,56,'U10',1),
 ('RL1A RL1B RL2A RL2B RL3A RL3B RL4A RL4B',31,55,'U10',4),
 ('RRUN CRUN',39,50,'U4',4),('RF23 CF23',24,16,'U23',3),
 ('RFE CFE RDE',16,6,'J4',3),('RFM CFM RDM',28,6,'J6',3),('RFP CFP RDP',40,6,'J5',3),
 ('RUA3A RUA3B RUA3C RUA3D RUB3',55,49,'U3',3),
 ('RUA4A RUA4B RUA4C RUA4D RUB4',28,42,'U4',4),
 ('RH7A RH7B RH7C RH7D RH7E RB7',57,58,'U7',3)]
for n in (6,7,8,11):
    GROUPS.append((f'RG{n} RG{n}A CG{n}A RG{n}B CG{n}B',None,None,f'Q{n}',3))
for n in (4,5):GROUPS.append((f'RPU{n}',None,None,f'Q{n}',4))
for n in (1,2,3,4):GROUPS.append((f'RK{n}',None,None,f'K{n}',4))
for n in (13,14,15,16,23,24,25):
    GROUPS.append((f'CX{n}',None,None,f'U{n}',0))
    GROUPS.append((f'RP{n}',None,None,f'U{n}',4))
    if n in (13,14):GROUPS.append((f'RT{n}A RT{n}B RT{n}C',None,None,f'U{n}',4))
    if n in (24,25):GROUPS.append((f'CT{n}',None,None,f'U{n}',1))
for n in ('CU3','CU4','CX7'):GROUPS.append((n,None,None,'U'+n[-1],0))
SKIP={'VP','GND','V3','VA','RAW'}

def extra():
    # Keep the high-current paths and their ground plane free of logic. Reserve mounting tool access.
    return [('F',(73.7,21.,105.,44.98)),('B',(71.,20.,105.,45.2)),
            ('F',(64.75,19.55,71.11,25.82)),('B',(64.75,19.55,71.11,25.82)),
            ('F',(59.15,25.7,69.25,38.8)),('B',(58.86,24.55,69.55,39.1)),
            ('F',(67.95,22.1,73.4,41.45)),('B',(67.95,22.,73.4,41.55)),
            ('F',(23.,26.,34.8,34.9)),('F',(33.,30.1,40.75,34.52)),
            ('B',(23.,25.,41.75,36.)),('F',(89.,30.,103.,41.45)),
            ('F',(64.79,48.86,70.,53.92)),('B',(64.61,45.19,71.,55.2))]


def jobs(p):
    options={}
    for group,x,y,a,priority in GROUPS:
        for key in group.split():
            r=p.ref.get(key,key)
            if r in p.top:continue
            assert r not in options
            tx,ty=p.top[a][:2]if x is None else (x,y)
            left,upper,right,lower=p.shapes[r]['court']
            size=(right-left)*(lower-upper)
            options[r]=(priority,-size,a,tx,ty)
    assert set(options)==set(p.rows)-set(p.top),set(p.rows)-set(p.top)-set(options)
    return sorted([(*v,r)for r,v in options.items()])


def place(p,both=False):
    # Grid cells record occupancy. Use a closed rectangle for parts and their full assembly bounds.
    scale=5
    ys,xs=np.mgrid[:H*scale+1,:W*scale+1]
    masks={'F':np.zeros(xs.shape,np.uint8),'B':np.zeros(xs.shape,np.uint8)}
    def add(face,b):
        x,y,u,v=b
        masks[face][max(0,round(scale*y)):round(scale*v)+1,max(0,round(scale*x)):round(scale*u)+1]=1
    positions=p.top.copy()
    for r,pose in positions.items():
        for f,b in p.faces(r,pose):add(f,b)
    for f,b in extra()+list(lower_clearance(p)):add(f,b)
    dense=[]
    target={}
    for pr,neg,anchor,tx,ty,r in jobs(p):
        q=p.shapes[r]
        tx0,ty0=tx,ty
        pairs=[]
        for side,net in p.rows[r]['pins'].items():
            for v,n in p.net[net]:
                if v not in positions:continue
                if net in SKIP and (v!=anchor or (net=='GND'and pr!=0)):continue
                if len(p.net[net])>8 and v!=anchor:continue
                px,py=p.pad(v,positions[v],n)
                pairs.append((side,px,py,(4 if pr==0 and net!='GND' else 1.6 if v==anchor else 1.)/math.sqrt(max(1,len(p.net[net])-1) if net not in SKIP else 1.)))
        # Keep the weighting local when a logic line drives multiple distant gates.
        best=(1e10,None)
        for face in ('F','B')if both else ('F',):
            block=masks[face]
            total=np.pad(block,((1,0),(1,0))).cumsum(0,dtype=np.int32).cumsum(1,dtype=np.int32)
            for angle in (0,90):
                l,t,u,v=box([0,0,angle],q)
                w,h=ceil(scale*(u+.055)),ceil(scale*(v+.055))
                assert abs(u+l)<.0001 and abs(t+v)<.0001
                edge_x=w+5;edge_y=h+5
                x=np.arange(edge_x,W*scale-edge_x+1)
                y=np.arange(edge_y,H*scale-edge_y+1)
                ll,rr=x-w,x+w+1
                top,bot=(y-h)[:,None],(y+h+1)[:,None]
                empty=(total[bot,rr]-total[bot,ll]-total[top,rr]+total[top,ll])==0
                yi,xi=np.nonzero(empty)
                if not len(yi):continue
                X,Y=x[xi]/scale,y[yi]/scale
                dist=(X-tx)**2+(Y-ty)**2
                idx=np.argpartition(dist,min(699,len(dist)-1))[:700]
                X,Y=X[idx],Y[idx]
                for a in (angle,angle-180):
                    sites={n:(xx,yy)for n,xx,yy,*_ in pads((0,0,a),q)}
                    score=np.sqrt(dist[idx])*(3.1 if pr==0 else 2.1)+(.2 if a else 0)
                    if face=='B':score+=6.0 if pr else 6.8
                    for side,xx,yy,weight in pairs:
                        sx,sy=sites[side]
                        score+=np.hypot(X+sx-xx,Y+sy-yy)*weight
                    i=int(score.argmin())
                    if score[i]<best[0]:
                        pose=[float(X[i]),float(Y[i]),a]+(['B']if face=='B'else[])
                        best=(float(score[i]),pose)
        if best[1]is None:raise ValueError((r,len(positions)))
        pose=best[1]
        positions[r]=pose
        for f,b in p.faces(r,pose):add(f,b)
        d=hypot(pose[0]-tx0,pose[1]-ty0)
        target[r]=dict(source=p.local(r),mm=d,anchor=anchor,priority=pr)
        if d>9 or (pr<=1 and d>4):dense.append((round(d,2),p.local(r),pose))
    return dict(positions=positions,back=sum(len(q)>3 for q in positions.values()),distance=target,
             outside=sorted(dense,reverse=True),total_distance=sum(r['mm']for r in target.values()))


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1]).resolve()
    assert root.name=='carrier-g'
    design=Layout(root)
    for face in sys.argv[2:]:
        assert face in ('front','both')
        result=place(design,face=='both')
        (root/(face+'.json')).write_text(json.dumps(result,indent=1)+'\n')
        print('arrange_g.py',face,len(result['positions']),result['back'],round(result['total_distance'],1),
              len(result['outside']),result['outside'][:7],flush=True)
