"""Try nearby free rectangles at 0.1 mm intervals. Check exact boxes separately."""
from carrier_map import board,spaces,midpoint
import numpy as np

def search(obstacles,at,dim,margin):
    w,h=np.array(dim)/2
    x,y=at
    for r in (12,25,45,80):
        xx=np.arange(max(915,int((x-r)*10)),min(1965,int((x+r)*10))+1)*.1
        yy=np.arange(max(665,int((y-r)*10)),min(1275,int((y+r)*10))+1)*.1
        gx,gy=np.meshgrid(xx,yy)
        ok=(gx>=91.5+w)&(gx<=196.5-w)&(gy>=66.5+h)&(gy<=127.5-h)
        # A 2 mm chamfer plus 1.5 mm inset along the edge normal.
        ok&=(54-abs(gx-144)-w+32-abs(gy-97)-h>=4.13)
        lo,hi=np.array([b for _,b in obstacles]).T.reshape(2,2,-1)
        a,b=np.searchsorted(xx,(lo[0]-w-margin,hi[0]+w+margin))
        c,d=np.searchsorted(yy,(lo[1]-h-margin,hi[1]+h+margin))
        hit=np.zeros((len(yy)+1,len(xx)+1),dtype=np.int32)
        for i,j,s in ((a,c,1),(b,d,1),(b,c,-1),(a,d,-1)):np.add.at(hit,(j,i),s)
        ok&=hit.cumsum(0).cumsum(1)[:-1,:-1]==0
        if ok.any():
            score=np.where(ok,(gx-x)**2+(gy-y)**2,np.inf)
            i,j=np.unravel_index(score.argmin(),score.shape)
            u,v=xx[j],yy[i]
            if score[i,j]<=r*r or r==80:
                return float(score[i,j]**.5),[round(float(q),6)for q in (u-w,v-h,u+w,v+h)]
    return 1e5,[]


def place(margin=.25):
    parts,fixed=board()
    # Keep the front face clear of the two J2 leads above the solder lands.
    x,y,u,v=parts['J2']['rect']
    fixed['F'].append(('J2 tails',[x-.9,y-.9,u+.9,v+.9]))
    req=spaces(parts)
    loc={}
    for key,r in req.items():
        home=r['anchor']
        near=midpoint(parts[home]['rect'])
        side=r['preferred']
        if key in ('C151','C160','R283','R285','R284'):
            ref=loc[{'C151':'U29','R284':'Q12'}.get(key,'U30')]
            near,side=midpoint(ref['rect']),ref['face']
        trials=[]
        for surface,penalty in [(side,0),('B'if side=='F'else'F',3.25)]:
            for size in [r['size'],r['size'][::-1]]:
                cost,area=search(fixed[surface],near,size,margin)
                trials.append((cost+penalty,surface,area))
        _,side,b=min(trials)
        if not b:raise ValueError('No room for '+key)
        fixed[side].append((key,b))
        loc[key]=dict(face=side,rect=b)
    return loc


if __name__=='__main__':
    from math import dist
    import sys,json
    from carrier_map import E
    assert __debug__ and sys.argv[1:] in ([],['--save'])
    parts,old=board()
    data=spaces(parts)
    proposal=place()
    for job in sorted({a['job'] for a in data.values()}):
        coords=sorted((round(dist(midpoint(v['rect']),midpoint(parts[data[k]['anchor']]['rect'])),3),k,v['face']) for k,v in proposal.items() if data[k]['job']==job)
        print(job,len(coords),coords[:1],coords[-1:])
    f=E/'placement.json'
    if sys.argv[1:]==['--save']:f.write_text(json.dumps(proposal,indent=1,sort_keys=True)+'\n')
    assert json.loads(f.read_bytes())==proposal
