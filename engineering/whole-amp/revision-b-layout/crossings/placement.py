"""Try one in-line jumper along each simple low-voltage front transfer. Keep all other copper fixed."""
from math import floor,degrees,atan2
from shapely import LineString,box
from shapely.affinity import rotate
from board import Shape,rounded,F
from hops import obstacles,conflicts
from local import DONORS,trial

STEP=.025


def probe(d,row,patterns):
    net=row['net']
    radius=row['width_mm']/2
    assert radius==.15 and row['transfer_to']==F and not row['left_behind']
    spans=[t for t in d.tracks if t.net==net and t.layer==row['layer']]
    items=list(obstacles(d,net))
    results=[]
    conflicts_by_track=[conflicts(t,items)for t in spans]
    count=sum(int(bool(a))for a in conflicts_by_track)
    assert count>0
    for kind,(pitch,across,along,r,w,h)in patterns:
        options=[]
        rejected=[]
        total=clear=fit=0
        for j,q in enumerate(spans):
            # Preserve both joints of this straight section. Each end must reach into its land.
            length=q.core.length
            reach=(pitch-along)/2+radius
            stop=floor((length*.5-reach+1.e-8)/STEP)
            if stop<0:continue
            total+=2*stop+1
            if count>1 or not conflicts_by_track[j]:continue
            (x,y),(a,b)=q.core.coords
            alpha=degrees(atan2(b-y,a-x))
            def point(s):return x+s*(a-x)/length,y+s*(b-y)/length
            near=[(u,g)for u,g in items if q.core.distance(u.core)<u.radius+g+4]
            boxes=[(k,box(*p['box']))for k,p in d.xy['parts'].items()if q.core.distance(box(*p['box']))<4]
            for i in range(-stop,stop+1):
                c=length/2+i*STEP
                endpoints=[point(c-pitch/2),point(c+pitch/2)]
                pads=[]
                for u,v in endpoints:
                    p=rounded(net,F,kind,u,v,along,across,r)
                    pads.append(Shape(net,F,rotate(p.core,alpha,origin=(u,v)),r,kind))
                if any(conflicts(p,near)for p in pads):continue
                # A trace end that already falls inside the land needs no added copper.
                links=[]
                for start,end in [(0.,c-pitch/2),(c+pitch/2,length)]:
                    if end>start:
                        links.append(Shape(net,F,LineString([point(start),point(end)]),radius,kind))
                if any(conflicts(t,near)for t in links):continue
                clear+=1
                u,v=point(c)
                court=rotate(box(u-h/2,v-w/2,u+h/2,v+w/2),alpha,origin=(u,v))
                site=dict(center_mm=[round(u,5),round(v,5)],angle=round(alpha,3))
                blocked=[k for k,t in boxes if court.intersects(t)]
                if blocked:
                    rejected.append(dict(**site,interference=sorted(blocked)))
                    continue
                fit+=1
                options.append(site)
        results.append(dict(package=kind,stations=total,clear=clear,fit=fit,examples=options[:3],overlaps=rejected[:3]))
    return dict(net=net,blocks_on=count,step_mm=STEP,tests=results)


def scan(boards,summary):
    shapes=[(kind,trial(boards[key],ref)) for kind,key,ref in DONORS]
    return [probe(boards[k],r,shapes) for k,z in summary.items()for r in z['hops']
            if r['simple'] and r['grade']=='process' and r['transfer_to']==F]
