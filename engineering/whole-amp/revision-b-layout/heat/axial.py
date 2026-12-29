"""Link individual through-hole leads and axial bodies to the loaded B1 boards."""
from dataclasses import dataclass,asdict
from math import pi
from pathlib import Path
import numpy as np
from scipy import sparse
from positions import geometry,positions

# Manufacturer dimensions in mm. The effective lead conductivity is a trial input.
PACKAGES={'FMP200':(9.,3.9,.55,2.),'MFR50S':(6.3,2.4,.55,.5)}


@dataclass(frozen=True)
class Body:
    identifier:str='leads'
    lead_W_mK:float=50.
    lift_mm:float=1.
    air_fraction:float=.5
    lead_diameter_factor:float=1.


def contacts(b,pad):
    k,w=b.contacts({'pads':[pad]})
    return k,w


def middle(b,a,z,l,d):
    # Project the cylinder under the actual body. This port represents local radiation.
    p0=np.array(a[2:4])
    p1=np.array(z[2:4])
    v=p1-p0
    pitch=float(np.linalg.norm(v))
    assert pitch>l
    u=v/pitch
    nx,ny=np.ceil(np.array([l,d])/.1).astype(int)
    x,y=np.meshgrid(((np.arange(nx)+.5)/nx-.5)*l,((np.arange(ny)+.5)/ny-.5)*d)
    px,py=(p0+p1)[:,None]/2+u[:,None]*x.ravel()+np.array([-u[1],u[0]])[:,None]*y.ravel()
    k,n=np.unique(b.index_at(0,px,py),return_counts=True)
    return pitch,(k,n/n.sum())


def parts(problem):
    byname={p['ref']:p['mpn'] for p in positions().values()}
    for i,(tag,k) in enumerate(problem.names):
        for name,(l,d,w,rated) in PACKAGES.items():
            if not byname[k].startswith(name):continue
            b=problem.m.net.boards[tag]
            first,second=geometry(tag)[k]['pads']
            assert first[0]=='1' and second[0]=='2' and min(first[7],second[7])>0
            pitch,view=middle(b,first,second,l,d)
            row=dict(tag=tag,index=i,key=k,part=byname[k],series=name,pitch_mm=pitch,
                     L_mm=l,D_mm=d,wire_mm=w,body_mm2=pi*d*(l+d*.5),rated_70_W=rated,
                     pad_nets=[first[1],second[1]])
            yield row,(contacts(b,first),contacts(b,second),view)


class Axial:
    """Eliminate each isothermal resistor body. Retain a three-port feedback term."""
    def __init__(self,p,design):
        self.settings=design
        self.units=[]
        contacts=[]
        for row,ports in parts(p):
            self.units.append(row)
            contacts.extend(ports)
        self.index=np.array([q['index'] for q in self.units])
        self.ref=[q['key'] for q in self.units]
        assert len(set(self.ref))==len(self.ref)==67 and 'R22' in self.ref
        i,w=zip(*contacts,strict=True)
        ptr=np.r_[0,np.cumsum([len(k) for k in i])]
        self.map=sparse.csr_matrix((np.concatenate(w),np.concatenate(i),ptr),shape=(len(i),p.n))
        assert max(abs(np.array(self.map.sum(axis=1)).ravel()-1))<1.e-10
        opt=p.m.options
        self.g=[]
        for x in self.units:
            l=(x['pitch_mm']-x['L_mm']+x['D_mm'])/2+design.lift_mm
            area=pi*(design.lead_diameter_factor*x['wire_mm']/2)**2
            wire=design.lead_W_mK*area/l*.001
            aperture=x['body_mm2']*1.e-6
            board=aperture*opt.exchange*(1-design.air_fraction)
            air=aperture*(opt.convection+opt.exchange*design.air_fraction)
            x.update(effective_length_mm=l,lead_W_K=wire,under_W_K=board,ambient_W_K=air)
            self.g.append([wire,wire,board,air])
        self.g=np.array(self.g)
        self.total=self.g.sum(axis=1)
        self.share=self.g[:,:3]/self.total[:,None]
        self.ga=self.g[:,3]

    def local(self,t):
        return (self.map@t).reshape(len(self.ref),3)

    def loss(self,v):
        return self.map.T@v.ravel()

    def source(self,w):
        return self.loss(self.share*w[:,None])

    def coupling(self,t):
        local=self.local(t)
        base=(self.share*local).sum(axis=1)
        return self.loss(self.g[:,:3]*(local-base[:,None]))

    def report(self,t,w,air):
        temp=self.local(t)
        body=w/self.total+(self.share*temp).sum(axis=1)
        flow=(body[:,None]-temp)*self.g[:,:3]
        outside=self.ga*body
        err=flow.sum(1)+outside-w
        assert max(abs(err))<1.e-10
        # Do not mistake heat conducted in from nearby packages for a negative dissipation.
        rows={}
        for x,p,lead,src,q,loss in zip(self.units,w,temp,body,flow,outside,strict=True):
            rows[x['key']]=dict(**x,power_W=float(p),pad_C=(lead[:2]+air).tolist(),under_C=float(lead[-1]+air),
                body_C=float(src+air),to_pad_W=q[:2].tolist(),to_under_W=float(q[-1]),to_air_W=float(loss),
                current_power_ratio_at70=float(p/x['rated_70_W']))
        deposits=self.loss(flow)
        assert np.max(abs(deposits-(self.source(w)-self.coupling(t))))<1.e-11
        return rows,deposits,float(sum(outside))
