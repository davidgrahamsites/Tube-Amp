"""Keep the four BY255P lead paths and the R503 body separate from every other B1 source."""
from dataclasses import dataclass,asdict
from math import pi
import numpy as np
from scipy import sparse
import axial

DICE=('D3','D4','D5','D6')
REFS=(*DICE,'R503')
REF_K_W=10.
REF_MM=9.5


@dataclass(frozen=True)
class Paths:
    label:str='scaled'
    length_share:float=1.
    factor:float=1.
    lift_mm:float=1.
    diode_L_mm:float=9.5
    diode_D_mm:float=5.3


CASES={v.label:v for v in (Paths(),Paths('fixed',0.),Paths('middle',.5),
      Paths('long',1.,1.,4.,7.2),Paths('weak',1.,2.,4.,7.2))}


def lead(pitch,opt):
    # Only the length-sensitive fraction scales. Use two equal lead paths in parallel.
    travel=(pitch-opt.diode_L_mm+opt.diode_D_mm)/2+opt.lift_mm
    r=opt.factor*REF_K_W*(1+opt.length_share*(travel/REF_MM-1))
    assert r>0. and pitch>opt.diode_L_mm
    return travel,r


class Extra(axial.Axial):
    """Use the same three-port elimination as the resistors. Diode heating uses the two pads only."""
    def __init__(self,p,d,opt):
        ctx=p.m.options
        power=p.m.net.boards['power']
        self.ref=list(REFS)
        self.index=np.array([p.ids.index(k) for k in REFS])
        self.units=[]
        self.g=[]
        points=[]
        nodes=axial.geometry('power')
        parts=axial.positions()
        for k in REFS:
            name=parts['power/'+k]['mpn']
            first,second=nodes[k]['pads']
            assert [first[0],second[0]]==['1','2']
            diode=k in DICE
            l,u=(opt.diode_L_mm,opt.diode_D_mm)if diode else(6.3,2.4)
            pitch,under=axial.middle(power,first,second,l,u)
            points.extend([axial.contacts(power,first),axial.contacts(power,second),under])
            if diode:
                assert name=='BY255P-E3/54' and min(abs(pitch-x)for x in [20.32,30.48])<.001
                length,r=lead(pitch,opt)
                wire=1/(2*r)
                board=air=0.
                note=dict(lead_pair_K_W=r,trial=asdict(opt))
            else:
                assert name=='FMP100JR-52-33K' and abs(pitch-10.16)<.001
                length=(pitch-l+u)/2+d.lift_mm
                wire=d.lead_W_mK*pi*(d.lead_diameter_factor*.55/2)**2/length*.001
                surface=pi*u*(l+u/2)*1.e-6
                board=surface*ctx.exchange*(1-d.air_fraction)
                air=surface*(ctx.convection+ctx.exchange*d.air_fraction)
                note=dict(lead_W_K=wire,under_W_K=board,ambient_W_K=air)
            self.g.append([wire,wire,board,air])
            self.units.append(dict(key=k,part=name,pitch_mm=pitch,L_mm=l,D_mm=u,effective_length_mm=length,**note))
        self.g=np.asarray(self.g)
        self.total=self.g.sum(axis=1)
        self.share=self.g[:,:3]/self.total[:,None]
        self.ga=self.g[:,3]
        i,w=zip(*points,strict=True)
        self.map=sparse.csr_matrix((np.concatenate(w),np.concatenate(i),np.r_[0,np.cumsum([len(v)for v in i])]),
                                   shape=(len(i),p.n))
        assert max(abs(np.array(self.map.sum(axis=1)).ravel()-1))<1.e-10

    def report(self,t,w,air):
        local=self.local(t)
        body=w/self.total+np.sum(self.share*local,axis=1)
        flow=(body[:,None]-local)*self.g[:,:3]
        outside=self.ga*body
        assert np.max(abs(flow.sum(axis=1)+outside-w))<1.e-10
        rows={}
        for x,p,temp,src,h,loss in zip(self.units,w,local,body,flow,outside,strict=True):
            k=x['key']
            if k in DICE:
                r=x['lead_pair_K_W']
                # Check the closed form, including heat arriving through the hotter lead.
                assert abs(src-.5*(temp[0]+temp[1])-p*r)<1.e-10
                assert abs(h[0]-.5*p-(temp[1]-temp[0])/(4*r))<1.e-10
                assert h[2]==loss==0.
            rows[k]=dict(**x,power_W=float(p),pad_C=(temp[:2]+air).tolist(),under_C=float(temp[-1]+air),
                         body_C=float(src+air),to_pad_W=h[:2].tolist(),to_under_W=float(h[-1]),to_air_W=float(loss))
        return rows,self.loss(flow),float(outside.sum())


class Bodies:
    def __init__(self,p,d,opt):
        self.base=axial.Axial(p,d)
        self.add=Extra(p,d,opt)
        self.ref=self.base.ref+self.add.ref
        self.index=np.r_[self.base.index,self.add.index]
        assert len(self.ref)==len(set(self.index))==72

    def source(self,w):return self.base.source(w[:-5])+self.add.source(w[-5:])

    def coupling(self,t):return self.base.coupling(t)+self.add.coupling(t)

    def report(self,t,w,air):
        a,p,b=self.base.report(t,w[:-5],air)
        z,q,c=self.add.report(t,w[-5:],air)
        assert not set(a).intersection(z)
        return {**a,**z},p+q,b+c
