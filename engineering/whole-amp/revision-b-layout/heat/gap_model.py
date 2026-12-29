"""Solve nearby axial bodies and C141 with heat exchange across their actual face gaps."""
from math import pi
import numpy as np
from scipy import sparse
from split_load import Pair,ports

FILM='C141'
RTH=31.       # K/W. KEMET R76, 0.47 µF, 630 V DC, 22.5 mm pitch
K_AIR=.03     # W/(m K). Fixed sensitivity in a narrow, still gap.
H_RAD=5.      # W/(m² K). Linear exchange sensitivity.


def add_body(obj,p,ids,template,name):
    i=obj.ref.index(template)
    row=dict(obj.units[i],key=name,part='FMP200JR-52-200K')
    obj.units[i]['part']=row['part']
    links=ports(p.m.net.boards['main'],ids[name]['pads'],row)
    k,w=zip(*links,strict=True)
    ptr=np.r_[0,np.cumsum([len(j)for j in k])]
    extra=sparse.csr_matrix((np.concatenate(w),np.concatenate(k),ptr),shape=(3,p.n))
    obj.map=sparse.vstack((obj.map,extra),format='csr')
    obj.g=np.vstack((obj.g,obj.g[i]))
    obj.ref.append(name)
    obj.units.append(row)
    assert abs(obj.map[-3:].sum()-3)<1.e-10
    return i


def faces(ids,choice):
    if choice=='off':return []
    worst=choice=='close'
    length,d,depth=(9.5,4.2,13.2) if worst else (9.,3.9,13.)
    pairs=[('R22','R145')]
    if 'R146'in ids:pairs.append(('R21','R146'))
    gaps=[]
    for a,b in pairs:gaps.append((a,b,ids[b]['origin'][1]-ids[a]['origin'][1]-d))
    y=ids[FILM]['origin'][1] if FILM in ids else 43.7
    gaps.append(('R22',FILM,ids['R22']['origin'][1]-y-.5*(d+depth)))
    assert 0<min(x[2]for x in gaps)
    area=length*d
    blocked=area/(pi*d*(length+d/2))
    # A flat, fully facing projection overstates cylinder overlap. Compare with no obstruction.
    return [dict(first=a,second=b,gap_mm=gap,area_mm2=area,shadow_fraction=blocked,
                 G_W_K=area*1.e-6*(K_AIR*1000/gap+H_RAD)) for a,b,gap in gaps]


class Neighbors:
    """Eliminate the small coupled body matrix. Return its heat flux to the PCB solver."""
    def __init__(self,p,design,ids,share=.5,choice='nominal'):
        self.pair=Pair(p,design,ids,share)
        self.index=self.pair.index
        self.ref=self.pair.ref
        self.reg=self.pair.model
        u=self.reg
        self.extra=None
        if 'R146'in ids:
            self.extra=add_body(u,p,ids,'R21','R146')
        # The C141 contact is the same weighted pad average as the PCB report.
        j=list(p.names).index(('main',FILM))
        contact=p.p[j:j+1]
        assert abs(contact.sum()-1)<1.e-10 and min(contact.data)>0
        u.map=sparse.vstack((u.map,contact,contact,contact),format='csr')
        u.g=np.vstack((u.g,[1./RTH,0.,0.,0.]))
        u.units.append(dict(key=FILM,part='R76PN34705050J',Rth_K_W=RTH))
        u.ref.append(FILM)
        self.links=faces(ids,choice)
        loss=np.zeros(len(u.ref))
        for link in self.links:
            for k in (link['first'],link['second']):
                if k!=FILM:loss[u.ref.index(k)]+=link['shadow_fraction']
        assert max(loss)<1
        u.g[:,3]*=1-loss
        self.lap=np.zeros((len(u.ref),len(u.ref)))
        for link in self.links:
            i,j=(u.ref.index(link[k])for k in ('first','second'))
            a=link['G_W_K']
            self.lap[i,i]+=a
            self.lap[j,j]+=a
            self.lap[i,j]-=a
            self.lap[j,i]-=a
        self.g=u.g[:,:3]
        system=self.lap+np.diag(u.g.sum(axis=1))
        self.inv=np.linalg.inv(system)
        assert np.linalg.eigvalsh(system)[0]>0 and np.min(self.inv)>-1.e-10
        assert np.max(abs(self.lap.sum(axis=1)))<1.e-12
        self.names=u.ref

    def heats(self,w):
        # The C141 self loss remains at its usual board or air ports. Add no second copy.
        split=self.pair.divide(w)
        if self.extra is not None:
            a=self.extra
            sub=.5*split[a]
            split[a]=sub
            split=np.r_[split,sub]
        assert abs(split.sum()-w.sum())<1.e-10
        return np.r_[split,0.]

    def source(self,w):
        return self.reg.loss(self.g*(self.inv@self.heats(w))[:,None])

    def coupling(self,t):
        local=self.reg.local(t)
        x=self.inv@(self.g*local).sum(axis=1)
        return self.reg.loss(self.g*(local-x[:,None]))

    def report(self,t,w,air):
        local=self.reg.local(t)
        power=self.heats(w)
        x=self.inv@(power+(self.g*local).sum(axis=1))
        flow=self.g*(x[:,None]-local)
        room=self.reg.g[:,3]*x
        neighbor=self.lap@x
        err=flow.sum(axis=1)+room+neighbor-power
        assert max(abs(err))<1.e-10 and abs(neighbor.sum())<1.e-10
        posted=self.reg.loss(flow)
        assert np.max(abs(posted-(self.source(w)-self.coupling(t))))<1.e-10
        rows={}
        for i,item in enumerate(self.reg.units):
            k=item['key']
            if k not in ['R21','R22','R145','R146',FILM]:continue
            rows[k]=dict(power_W=float(power[i]),body_C=float(x[i]+air),to_air_W=float(room[i]),
                board_ports_C=(local[i]+air).tolist(),to_board_W=flow[i].tolist(),
                to_neighbors_W=float(neighbor[i]),conductance_W_K=self.reg.g[i].tolist(),
                residual_W=float(err[i]))
        for link in self.links:
            i,j=[self.names.index(link[k])for k in ('first','second')]
            link['W_first_to_second']=float((x[i]-x[j])*link['G_W_K'])
        return rows,posted,float(room.sum())
