"""Reserve service labels outside pads, package shadows, polarity marks and cutouts."""
import json,sys,math,csv
from collections import defaultdict,Counter
from pathlib import Path
import shapely as sh
import numpy as np
from references import OUT,HERE
from registry import registry
def reach(b):
    lines=[]
    holes=[]
    for shape,a,c in b['outline']:
        if shape==3:holes.append(sh.Point(*a).buffer(math.dist(a,c)+.33))
        elif shape==0:lines.append(sh.LineString([a,c]))
        else:holes.append(sh.Point((a[0]+c[0])/2,(a[1]+c[1])/2).buffer(math.dist(a,c)*.5+.33))
    edge=max(sh.get_parts(sh.polygonize(lines)),key=lambda x:x.area).buffer(-.36)
    for el in lines:
        if sh.contains(edge,el):holes.append(el.buffer(.62))
    return edge,holes
def fixtures(b,marks,cases):
    edge,slots=reach(b)
    out={}
    for side,back in [('F',False),('B',True)]:
        boxes=list(slots)
        for kind,a,*other in marks['locks'].get(side,[]):
            if kind=='line':boxes.append(sh.LineString([a,other[0]]).buffer(other[1]*.5+.219,quad_segs=3))
            else:boxes.append(sh.box(*a).buffer(.215,quad_segs=2))
        for r,p in b['parts'].items():
            if r in cases and p['back']==back:
                xl,yn,_,xr,yp,_=cases[r]['bounds']
                boxes.append(sh.box(xl,-yp,xr,-yn).buffer(.08,quad_segs=2))
            for q in p['pads']:
                if not q['drill'][0] and (back!=p['back']or not q['pin']):continue
                x,y=q['xy']
                w,h=q['size']
                if q['angle']%180==90:w,h=h,w
                if q['shape']==0 and abs(w-h)<.01:
                    boxes.append(sh.Point(x,y).buffer(w*.5+.2,quad_segs=6))
                else:boxes.append(sh.box(x-w*.5-.185,y-h*.5-.185,x+w*.5+.185,y+h*.5+.185))
        out[side]=sh.STRtree(boxes)
    sh.prepare(edge)
    return edge,out
def search(ext,w,h,old=None,extra=0):
    xl,yt,xr,yb=ext
    x,y=(xl+xr)/2,(yt+yb)/2
    options=[]
    # Prefer horizontal left-to-right text near the same part and connector key.
    for angle,u,v in ((0,w,h),(90,h,w)):
        points=[]
        if old and old[0] and old[4]%180==angle:points.append((old[2],old[3],.15))
        gaps=(.02,.4,.82,1.32,1.95,2.8,3.6) if not extra else (.05,.8,1.55,2.6,4,5,6)
        for gap in gaps:
            for ax,ay,c,limit,pen in [(0,-1,(yb-yt+v)/2,(xr-xl)/2,0),(0,1,(yb-yt+v)/2,(xr-xl)/2,.06),
                                     (-1,0,(xr-xl+u)/2,(yb-yt)/2,.42),(1,0,(xr-xl+u)/2,(yb-yt)/2,.52)]:
                span=limit+1.2+extra
                for dr in np.arange(0,span+.1,.55 if span<5 else 1.1):
                    for offset in ([-dr,dr] if dr else [0]):
                        px=x+(c+gap)*ax+offset*abs(ay)
                        py=y+(c+gap)*ay+offset*abs(ax)
                        points.append((px,py,pen+gap*1.3+abs(offset)*.45+max(0,abs(offset)-limit)))
        options.extend([(round(px,3),round(py,3),angle,cost+.79*(angle!=0),u*.5,v*.5)for px,py,cost in points])
    return sorted(options,key=lambda r:r[3])
def grid(ext,w,h,radius):
    xl,yt,xr,yb=ext
    x,y=(xl+xr)*.5,(yt+yb)*.5
    results=[]
    for ang,dx,dy in ((0,w/2,h/2),(90,h/2,w/2)):
        for tx in np.arange(xl-radius,xr+radius,.32):
            for ty in np.arange(yt-radius,yb+radius,.32):
                gx=max(0,xl-tx,tx-xr)
                gy=max(0,yt-ty,ty-yb)
                if gx<dx and gy<dy:continue
                dist=math.hypot(gx,gy)
                if dist>radius:continue
                results.append((round(tx,3),round(ty,3),ang,dist+.15*math.hypot(tx-x,ty-y)+.4*(ang!=0),dx,dy))
    return sorted(results,key=lambda v:v[3])
def clear(edge,tree,options):
    x,y,_,_,w,h=np.array(options).T
    checks=sh.box(x-w,y-h,x+w,y+h)
    free=sh.contains(edge,checks)
    free[tree.query(checks,predicate='intersects')[0]]=False
    return [(options[i],checks[i])for i in np.flatnonzero(free)]
def pick(options,reserved):
    if not options:return None
    tree=sh.STRtree(reserved)
    hits=set(tree.query([o[1]for o in options],predicate='intersects')[0]) if reserved else set()
    return next((item for i,item in enumerate(options)if i not in hits),None)
def label(board,b,marks,cases):
    edge,trees=fixtures(b,marks,cases)
    use=defaultdict(list)
    refs={}
    far=[]
    skipped=[]
    queue=[]
    for ref,p in b['parts'].items():
        side='B'if p['back']else 'F'
        width=marks['dimensions'][ref][0][0]
        if width>1.79*len(ref):raise ValueError((ref,width))
        dims=(width-.055,1.32)
        old=p['legend'] if p['legend'][1][0]==side else None
        avail=clear(edge,trees[side],search(p['yard'],*dims,old))
        queue.append((len(avail),ref,side,avail,dims))
    priority={'R213','Q11','R134','R128','R1','R190','R7','U13','R188','C138','C111','R191'}
    for _,r,side,avail,dims in sorted(queue,key=lambda e:(board=='return' and e[1]not in priority,e[0],e[1])):
        p=b['parts'][r]
        item=pick(avail,use[side])
        width=.81
        if not item:
            # Search continuous local lanes beside compact SMD banks.
            for width in (.81,.72):
                u=(dims[0]-.16)*width/.81+.16
                more=grid(p['yard'],u,dims[1],3.6 if width==.81 else 5.4)
                item=pick(clear(edge,trees[side],more),use[side])
                if item:break
        if not item:
            width=.81
            side='F' if side=='B'else 'B'
            if any(q['drill'][0]for q in p['pads']):
                back=clear(edge,trees[side],search(p['yard'],*dims))
            else:
                # Use the opposite face directly behind an SMD only if no adjacent label fits.
                a,b0,c,d=p['yard']
                x,y=(a+c)*.5,(b0+d)*.5
                options=[]
                for ang,u,v in ((0,*dims),(90,*reversed(dims))):
                    for du in np.arange(-2,2.05,.25):
                        for dv in np.arange(-2,2.05,.25):
                            options.append((round(x+du,3),round(y+dv,3),ang,math.hypot(du,dv)+.25*(ang>0),u*.5,v*.5))
                back=clear(edge,trees[side],sorted(options,key=lambda v:v[3]))
            item=pick(back,use[side])
            if item:far.append(r)
        if not item:
            # Last pass for the service carrier. Try both faces after reserving all polarity marks.
            original='B' if p['back'] else 'F'
            width=.72
            for side in [original,'F' if original=='B'else 'B']:
                final=grid(p['yard'],(dims[0]-.16)*width/.81+.16,dims[1],6.9)
                item=pick(clear(edge,trees[side],final),use[side])
                if item:
                    if side!=original:far.append(r)
                    break
        if not item:
            skipped.append(r)
            continue
        (x,y,angle,c,*_),area=item
        use[side].append(area.buffer(.185,quad_segs=2))
        refs[r]=[side,x,y,angle,1,.16,width]
    messages=[]
    # Put function names next to the header reference where the same side has room.
    for ref,value in NAMES.get(board,{}).items():
        p=b['parts'][ref]
        side='B'if p['back']else 'F'
        if ref not in refs:continue
        opts=clear(edge,trees[side],search(p['yard'],len(value)*.87+.23,1.27))
        item=pick(opts,use[side])
        if not item:continue
        (x,y,ang,c,*_),rect=item
        if c>2.25:continue
        messages.append([value,side,x,y,ang])
        use[side].append(rect.buffer(.15))
    print(board,'placed',len(refs),'other face',len(far),'optional tags',len(messages),'unplaced',len(skipped),skipped[:7],flush=True)
    return dict(refs=refs,other_side=far,unplaced=skipped,messages=messages)
NAMES={'main':{**{f'J100{i}':f'V{i}'for i in range(1,5)},**{f'J10{i+10}':f'RV{i}'for i in range(1,10)},
             'J1005':'COIL','J1006':'GRID','J1007':'FEED','J1008':'INPUT','J1009':'REF','J1010':'FB','JM906':'FILTER','JM907':'DRY'},
       'power':dict(J1101='COIL',J1102='RAILS',J1103='RESET',J1104='BIAS',J1105='FEED',J1106='RAW',
                    J1107='CT',J1108='HEAT',J1109='HV',J1110='PRE',J1111='SCREEN',J1112='R234',
                    JC031='PERMIT',JC032='CUT IN',JC033='CUT OUT',JC034='DET A',JP026='START'),
       'reverb':{'JR7':'WET','R605':'OFF BOARD'}}
def run():
    boards,places,_=registry()
    ink=json.loads((OUT/'silk_input.json').read_text())
    cases=json.loads((OUT/'clearance.json').read_text())['sets']
    res={k:label(k,b,ink[k],cases[k]['bodies'])for k,b in boards.items()}
    (OUT/'marks.json').write_text(json.dumps(res,sort_keys=True,separators=(',',':'))+'\n')
if __name__=='__main__':
    assert sys.argv[1:]==['--save']
    run()
