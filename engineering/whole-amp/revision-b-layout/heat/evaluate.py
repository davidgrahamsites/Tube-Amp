"""Apply the input power exactly once. Report energy exchange and temperatures independently."""
from dataclasses import asdict
import numpy as np
from assembly import Model,Conditions,TABS
from influence import pads
from transfer import Transfer
from scenarios import loadout,full


def stats(a,h):
    y,x=np.unravel_index(np.nanargmax(a),a.shape)
    return dict(peak_C=float(a[y,x]),xy_mm=[float((x+.5)*h),float((y+.5)*h)],
                p95_C=float(np.nanpercentile(a,95)),mean_C=float(np.nanmean(a)))


def temperatures(g,rise,air):
    # Front and back temperature contours sit at the outer foil nodes.
    b={}
    for tag,q in g.net.boards.items():
        z=[stats(q.cells(rise,c)+air,q.h) for c in range(len(q.index))]
        b[tag]=dict(front=z[0],back=z[-1],layers=z,peak_C=max(s['peak_C'] for s in z))
    return b


class Problem:
    def __init__(self,folder,h,opt=Conditions(),testing=False):
        self.h=h
        self.m=Model(folder,h,opt)
        self.n=self.m.net.size
        self.t=Transfer(self.m,coarse_ok=testing)
        self.names,self.p=pads(self.m)
        self.ids=[r for tag,r in self.names]
        self.deposit=self.p.copy().tolil()
        for i,k in enumerate(self.ids):
            if k in TABS:
                self.deposit.rows[i]=[self.m.chips[k]]
                self.deposit.data[i]=[1.]
        self.deposit=self.deposit.tocsr()
        assert max(abs(np.array(self.deposit.sum(axis=1)).ravel()-1))<1.e-9
        self.material=np.array([1. if k in TABS else opt.to_board for k in self.ids])
        self.air=opt.air
        self.tag=opt.identifier

    def inputs(self,s,event=None):
        w=loadout(s,event)
        home=np.asarray([w[k] or 0. for k in self.ids])
        foil,detail=self.t.apply(s,event)
        ref=home*self.material
        body=home-ref
        inlet=self.deposit.T@ref
        paths=self.t.matrix@foil
        total=inlet+paths
        boards={}
        for k,b in self.m.net.boards.items():
            sel=np.array([tag==k for tag,r in self.names])
            valid=b.index[b.index>=0]
            conductor=float(sum(v['W'] or 0. for v in detail[k].values()))
            plated=float(sum(v['hole_W'] or 0. for v in detail[k].values()))
            assert abs(paths[valid].sum()-conductor)<1.e-10
            lands=float(inlet[valid].sum())
            assert abs(sum((w[r] or 0.)*self.m.options.to_board for tag,r in self.names
                             if tag==k and r not in TABS)-lands)<1.e-9
            boards[k]=dict(part_W=float(home[sel].sum()),via_W=plated,copper_W=conductor,
                    to_lands_W=lands,to_device_W=float(ref[sel].sum()-lands),
                    direct_to_air_W=float(body[sel].sum()),represented_W=float(home[sel].sum()+conductor))
        assert abs(home.sum()+self.t.watt@foil-total.sum()-body.sum())<1.e-8
        return total,dict(per_board=boards,part_W=float(home.sum()),to_nodes_W=float(total.sum()),
                direct_to_air_W=float(body.sum()),copper_W=float(sum(a['copper_W'] for a in boards.values())),
                combined_W=float(total.sum()+body.sum())),detail,ref,foil

    def summarize(self,s,event,t,budget,heat,paths,keep=True):
        lands=self.p@t+self.air
        rows={}
        for j,(tag,k) in enumerate(self.names):
            ix=self.p.indices[self.p.indptr[j]:self.p.indptr[j+1]]
            rows[k]=dict(mean_C=float(lands[j]),peak_C=float(max(t[ix])+self.air))
        residual=budget['out_W']+heat['direct_to_air_W']-heat['combined_W']
        assert abs(residual)<1.e-6
        r=dict(condition=asdict(self.m.options),mm=self.h,nodes=self.n,input=full(s),event=event,
              totals=heat,conservation_error_W=residual,balance=budget,board=temperatures(self.m,t,self.air),
              land_C=rows,return_step_mm=self.t.plan)
        if keep:
            r['paths']=paths
            if event:
                r['isolated_part_W']=loadout(s,event)
                r['input']=dict(assumption='Ideal 13.2 V source. No interruption. Only charge the named branches.',
                          header_ohm=s.jack_R)
            else:
                r.update(parts=s.lands,external=s.off)
        return r

    def solve(self,s,event=None,keep=True):
        src,q,d,_,_=self.inputs(s,event)
        t,b=self.m.solve(src)
        x=self.summarize(s,event,t,b,q,d,keep)
        print('evaluate.py',self.tag,self.h,s.index,s.row.get('profile','reference'),(event or {}).get('active','loaded'),
              'heat',round(q['combined_W'],4),'peak',[round(v['peak_C'],4) for v in x['board'].values()],
              'tabs',[round(v,3) for v in b['junction_C'].values()],flush=True)
        return x,t

    def contours(self,t):
        q={}
        for tag,b in self.m.net.boards.items():
            for label,z in [('front',0),('back',-1)]:
                q[tag+'_'+label]=np.round(b.cells(t,z)+self.air,4).astype(np.float32)
        return q
