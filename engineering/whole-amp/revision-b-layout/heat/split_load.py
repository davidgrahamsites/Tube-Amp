"""Divide one 100 kΩ branch between two 200 kΩ axial resistors at their actual pad positions."""
import numpy as np
import axial
from split_stack import design


def ports(board,pads,item):
    a,b=pads
    pitch,view=axial.middle(board,a,b,item['L_mm'],item['D_mm'])
    assert abs(item['pitch_mm']-pitch)<1e-6
    ids=[]
    for cols,values in [axial.contacts(board,a),axial.contacts(board,b),view]:
        assert abs(values.sum()-1)<1e-10
        ids.append((cols,values))
    return ids


class Pair:
    """Keep one electrical entry. Give each resistor an independent body and two leads."""
    def __init__(self,p,d,rows,split):
        self.model=axial.Axial(p,d)
        obj=self.model
        self.index=obj.index
        self.ref=obj.ref.copy()
        pos=self.ref.index('R22')
        self.pos=pos
        self.split=split
        assert 0<split<1
        prototype=obj.units[pos]
        assert prototype['part']=='FMP200JR-52-100K'
        prototype['part']=design.PART
        obj.units.append(dict(prototype,key=design.NEW))
        obj.ref.append(design.NEW)
        board=p.m.net.boards['main']
        links=obj.map.tolil()
        links.resize((len(obj.ref)*3,p.n))
        for ix,ref in ((pos,'R22'),(len(obj.ref)-1,design.NEW)):
            a=ports(board,rows[ref]['pads'],prototype)
            for j,(idx,value) in enumerate(a):
                links.rows[ix*3+j]=list(map(int,idx))
                links.data[ix*3+j]=list(map(float,value))
        obj.map=links.tocsr()
        assert max(abs(obj.map.sum(axis=1).A1-1))<1e-10
        obj.g=np.vstack((obj.g,obj.g[pos]))
        obj.total=obj.g.sum(axis=1)
        obj.share=obj.g[:,:3]/obj.total[:,None]
        obj.ga=obj.g[:,3]

    def divide(self,w):
        a=np.r_[w,w[self.pos]*(1-self.split)]
        a[self.pos]=w[self.pos]*self.split
        assert abs(a.sum()-w.sum())<1.e-10
        return a

    def source(self,w):return self.model.source(self.divide(w))

    def coupling(self,t):return self.model.coupling(t)

    def report(self,t,w,air):
        return self.model.report(t,self.divide(w),air)


def replace_land_values(v,p,t,rows):
    for ref,q in rows.items():
        idx,weight=p.m.net.boards['main'].contacts(q)
        z=t[idx]+p.air
        v['land_C'][ref]=dict(mean_C=float(z@weight),peak_C=float(z.max()))
