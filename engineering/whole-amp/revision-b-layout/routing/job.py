"""Translate measured geometry to a route job and return explicit segments in millimeters."""
import argparse
from pathlib import Path
import json
import subprocess
import sys
from collections import defaultdict

BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/'placement'))
from centers import model,read,HERE,placed,distance,gap
from paths import E,sha,dump
from preferences import section
ROOT=Path(__file__).parent


def make(folder,tag,plan,choice=None):
    parts,cfg,classes=model(folder,tag)
    f=choice or E/(tag+'-placement.json')
    layout=read(f)
    assert layout['tag']==tag and not layout['issues']
    assert read(folder/(tag+'-parts.json'))['parts']==read(E/(tag+'-source.json'))['positions']
    h=plan['step']
    w,d=map(max,zip(*cfg['outline']))
    count=plan.get('trial_layers',cfg['layers'])
    assert count in (2,4,6,8)
    labels=sorted({v['level'] for v in classes.values()}|{'process','milling'})
    ids={name:n+1 for n,name in enumerate(sorted(classes))}
    pads=defaultdict(list)
    blocks=[]
    all_lay=(1<<count)-1
    cuts=read(HERE/(tag+'.json')).get('cuts',[])
    points={}
    starts={}
    if plan.get('toe_routes'):
        assert tag=='power'
        import launch
        if 'original' in plan:plan['fixed']=list(plan['original'])
        else:plan['fixed']=[v for v in plan.get('fixed',[]) if v[0] in plan.get('skip',[])]
        starts=launch.add(parts,layout['centers'],plan['fixed'])
    if plan.get('pours'):
        import feeds
        plan['supply_vias']=list(plan.get('fixed_vias',[]))+feeds.feed(parts,layout,plan,starts)
        for net,x,y,diam,drill in plan['supply_vias']:
            blocks.append((x,y,x,y,0,0,diam/2,all_lay,ids[net],labels.index(classes[net]['level']),5))
    complete=set()
    for ref,item in parts.items():
        for idx,row in enumerate(placed(item,layout['centers'][ref])):
            pin,name,level,x,y,a,b,rad,dx,dy=row
            key=ref+'.'+pin
            layer=all_lay if dx else 1
            # -2 is a mechanical slot. -1 is unassigned exposed metal.
            net=ids.get(name,-2 if level=='milling' else -1)
            mask=layer
            kind=0
            if level=='milling':kind=2
            elif ref.startswith('H'):kind=3
            blocks.append((x,y,x,y,a/2-rad,b/2-rad,rad,mask,net,labels.index(level),kind))
            if name in ids:
                if key in starts:
                    net_here,xy=starts[key]
                    assert net_here==name
                    if (name,xy) not in complete:
                        pads[name].append((*xy,.32,.32,.16,1,key))
                        complete.add((name,xy))
                else:
                    pads[name].append((x,y,a,b,rad,layer,key))
                points.setdefault(key,[]).append([name,x,y,layer])
                if key=='NT630.2':
                    # Keep unrelated copper away from the exposed net tie links.
                    a,b=(.88,4.8) if layout['centers'][ref][2]%180 else (4.8,.88)
                    blocks.append((x,y,x,y,a,b,.15,1,-1,labels.index('process'),4))
    # A sense branch meets the return only at the selected jack pad.
    for branch,jack in plan.get('kelvin',{}).items():
        name,x,y,_=points[branch][0]
        other,a,b,_=points[jack][0]
        assert tag=='reverb' and name==other=='PICKUP_REF'
        path=[v[2:6] for v in plan['fixed'] if v[0]==name and v[1]==0]
        assert path[0][:2]==[x,y] and path[-1][2:]==[a,b]
        assert all(u[2:]==v[:2] for u,v in zip(path,path[1:]))
        assert 0 not in plan['layers'][name]
        pads[name]=[v for v in pads[name] if v[-1]!=branch]
    for name,layer,x,y,u,v,width in plan.get('fixed',[]):
        z=classes[name]
        assert width>=z['floor']
        blocks.append((x,y,u,v,0,0,width/2,1<<layer,ids[name],labels.index(z['level']),1))
    route=[]
    keys=sorted(pads)
    for name in keys:
        ps=pads[name]
        if len(ps)<2 or name in plan.get('skip',[]):continue
        z=classes[name]
        width,rank=section(tag,name,z,ps,plan)
        route.append((rank,name,ps,z,width))
    route.sort()
    task=[(w,d,h,count,len(labels),len(cuts),len(blocks),len(route),ids['GND'],plan['via'][0],
          plan.get('via_penalty',6),plan.get('budget',300000))]
    for a in labels:
        task.append([q for b in labels for q in (gap(a,b),distance(a,b))])
    task+=cuts+blocks
    for rank,name,ps,z,width in route:
        planes=plan.get('plane_layers',[1]) if name=='GND' else []
        allowed=plan.get('layers',{}).get(name,list(range(count)) if name=='GND' else
                      [n for n in range(count) if n not in plan.get('plane_layers',[1])
                       and n not in {x[0] for x in plan.get('pours',{}).values()}])
        task.append((ids[name],name,width,labels.index(z['level']),z['air'],len(ps),
                     sum(1<<i for i in allowed),sum(1<<i for i in planes)))
        if name in plan.get('root',{}):
            pin=plan['root'][name]
            assert pin in {r[-1] for r in ps}
            ps.sort(key=lambda p:p[-1]!=pin)
        task+=ps
    return '\n'.join(' '.join(map(str,row))for row in task)+'\n',points


def run(work,tag,trial,profile,choice=None):
    recipe=ROOT/(tag+'.json')
    plan=read(profile or recipe)
    raw,ends=make(work,tag,plan,choice)
    outfile=work/(tag+'-'+trial+'.json')
    result=subprocess.run([str(work/'router')],input=raw,text=True,capture_output=True)
    if result.returncode:
        raise RuntimeError((result.returncode,result.stderr[-500:]))
    data=dict(tag=tag,step_mm=plan['step'],placement=sha(choice or E/(tag+'-placement.json')),
              source=sha(E/(tag+'-source.json')),recipe=plan,tracks=list(plan.get('fixed',[])),vias=list(plan.get('supply_vias',[])),missed=[],release=False)
    for line in result.stdout.splitlines():
        kind,net,*v=line.split()
        if kind=='T':
            layer,x,y,u,z,width=map(float,v)
            data['tracks'].append([net,int(layer),x,y,u,z,width])
        elif kind=='V':
            data['vias'].append([net,*map(float,v),*plan['via']])
        elif kind=='X':
            data['missed'].append([net,*v])
        else:raise ValueError(line)
    # Split a continuous segment at the exact via center before handing it to KiCad.
    from joins import junctions
    data['tracks']=junctions(data['tracks'],data['vias'])
    dump(outfile,data)
    print('job.py',tag,trial,len(data['tracks']),'tracks',len(data['vias']),'vias',
          len(data['missed']),'missed',data['missed'][:12],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('tag')
    p.add_argument('trial')
    p.add_argument('--profile',type=Path)
    p.add_argument('--choice',type=Path)
    q=p.parse_args()
    run(q.folder,q.tag,q.trial,q.profile,q.choice)
