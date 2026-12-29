"""Place around defined schematic blocks. Keep mechanical and connector anchors fixed."""
from collections import defaultdict
from itertools import combinations
from math import hypot
import argparse
import json
import subprocess
from centers import model,read,drawing,rect,placed,HERE,Path,distance,gap
from domain import FACE

# Skip plane connections and common supplies in the length cost. Add the real bypass links separately.
IGNORED={'GND','+12V','+15V','-15V','+5V','VREF5','B_RAW','B_PRE','B_EARLY','B_SCREEN'}
PREFERRED={'REC_IN','REC_FB','OTA_IO','OTA_MINUS','DRV_FB','REC_OUT','SUM','OUT_FB','TANK_OUT',
    'U4_SET','U6_SET','U4_ILIM','BRK_SLEW','BRK_LIMIT','NFB_NODE','INPUT','FX_LV_GAIN_OUT'}


def task(parts,cfg,anchors,previous,seed,steps):
    names=sorted(parts)
    hints={}
    for group in anchors['groups']:
        x,y,deg,force,members=group
        for ref in members.split():
            assert ref in parts and ref not in hints,ref
            hints[ref]=(x,y,deg,0,force)
    for i in anchors.get('locks',{}):
        hints[i]=(*anchors['locks'][i],1,0)
    for i,xy in cfg['mounts'].items():
        hints[i]=(*xy,0,1,0)
    for i,values in anchors.get('align',{}).items():
        hints[i]=(*values[:3],2,values[3])
    assert set(hints)==set(parts),(set(hints)-set(parts),set(parts)-set(hints))
    labels=sorted({p[1] for part in parts.values() for p in part['pads']})
    levels=sorted({p[2] for part in parts.values() for p in part['pads']})
    connected=defaultdict(list)
    data=[]
    for i,name in enumerate(names):
        m=parts[name]
        w,h=m['size']
        x,y,angle,mode,force=hints[name]
        px,py,a=previous.get(name,(x,y,angle)) if mode!=1 else (x,y,angle)
        data.append((name,w/2,h/2,x,y,int(angle//90)%4,mode,force,len(m['pads']),px,py,int(a//90)%4))
        for t,(no,n,l,u,v,pw,ph,r,*_) in enumerate(m['pads']):
            connected[n].append((i,t))
            data.append((labels.index(n),levels.index(l),u,v,pw/2,ph/2,r))
    links=[]
    for n,ends in connected.items():
        if n in IGNORED:continue
        for (i,k),(j,m) in combinations(ends,2):
            if i!=j:
                weight=2.5 if n in PREFERRED else 1.
                links.append((i,k,j,m,weight/(len(ends)-1)))
    for row in anchors.get('links',[]):
        def index(label):
            ref,_,num=label.partition('.')
            pin=-1 if not num else next(i for i,z in enumerate(parts[ref]['pads']) if z[0]==num)
            return names.index(ref),pin
        a=index(row[0])
        for node in row[2].split():
            links.append((*a,*index(node),row[1]))
    w,h=map(max,zip(*cfg['outline']))
    cuts=anchors.get('cuts',[])+anchors.get('reserve',[])
    rows=[(w,h,len(names),len(levels),len(cuts),len(links),seed,steps)]
    for level in levels:
        rows.append([max(1.35,FACE[level]+.32)]+[distance(level,other)+(.33 if distance(level,other)<.5 else .42) for other in levels])
    return '\n'.join(' '.join(map(str,row)) for row in rows+cuts+data+links)+'\n'


def screen(parts,centers,cfg,anchors):
    issues=[];pads={};boxes={}
    w,h=map(max,zip(*cfg['outline']))
    for ref,p in parts.items():
        pos=centers[ref]
        box=rect(p,pos)
        x,y,u,v=box
        boxes[ref]=box
        if min(x,y,w-u,h-v)<0:issues.append((ref,'edge'))
        for a,b,c in anchors.get('cuts',[]):
            if u>a and x<b and v>c:issues.append((ref,'step'))
        pads[ref]=list(placed(p,pos))
    for ref,rows in pads.items():
        for num,net,level,x,y,pw,ph,*_ in rows:
            if level!='milling':continue
            for other,(l,t,r,z) in boxes.items():
                if other==ref:continue
                gap=max(l-x-pw/2,x-r-pw/2,t-y-ph/2,y-z-ph/2)
                if gap<.04:issues.append((ref,other,'slot to body',round(gap,2)))
    for a,b in combinations(parts,2):
        x,y,u,v=boxes[a]
        l,t,r,z=boxes[b]
        sep=max(l-u,x-r,t-v,y-z)
        if sep>10.6:continue
        if sep<.04:issues.append((a,b,'body',round(sep,2)))
        for pa in pads[a]:
            for pb in pads[b]:
                if pa[1]==pb[1]:continue
                need=distance(pa[2],pb[2])
                if sep>need:continue
                rad=pa[7]+pb[7]
                dx=max(0,abs(pa[3]-pb[3])-(pa[5]+pb[5])/2+rad)
                dy=max(0,abs(pa[4]-pb[4])-(pa[6]+pb[6])/2+rad)
                d=hypot(dx,dy)-rad
                if d<need-.0001:issues.append((a+'.'+pa[0],b+'.'+pb[0],round(d,3),need))
    return issues


def propose(folder,tag,seed,steps,start):
    parts,cfg,_=model(folder,tag)
    spec=read(HERE/(tag+'.json'))
    raw=task(parts,cfg,spec,start,seed,steps)
    proc=subprocess.run([str(folder/'pack')],text=True,input=raw,capture_output=True,check=True)
    centers={}
    for row in proc.stdout.splitlines():
        ref,x,y,ang=row.split()
        centers[ref]=[float(x),float(y),[0,90,180,-90][int(ang)]]
    issues=screen(parts,centers,cfg,spec)
    print(tag,seed,len(parts),'items',len(issues),'external placement findings',issues[:8],flush=True)
    payload=dict(tag=tag,seed=seed,steps=steps,centers=centers,origins=drawing(parts,centers),issues=issues)
    (folder/(tag+'-place-'+str(seed)+'.json')).write_text(json.dumps(payload,indent=1)+'\n')
    return payload


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path)
    p.add_argument('tag')
    p.add_argument('seed',type=int,nargs='+')
    p.add_argument('--steps',type=int,default=390)
    p.add_argument('--start',type=Path)
    args=p.parse_args()
    for n in args.seed:
        propose(args.work,args.tag,n,args.steps,read(args.start)['centers'] if args.start else {})
