"""Measure every complete 20 kHz period before the native trace is reduced to its end windows."""
from pathlib import Path
import numpy as np
import json
from long_e import COUNT,sha,read
from steady_read import cm,h,HZ
LO,HI=h.LIMITS


def periods(t,v,count):
    assert t[0]==0. and abs(t[-1]-count/HZ)<1.e-11 and len(t)==len(v)
    assert np.all(np.diff(t)>0) and np.isfinite(v).all()
    edges=np.arange(count+1)/HZ
    offsets=np.searchsorted(t,edges)
    rows=[]
    for j in range(1,count+1):
        left,right=max(0,offsets[j-1]-1),min(len(t),offsets[j]+2)
        x,y=cm.section(t[left:right],dict(z=v[left:right]),edges[j-1],edges[j])
        a=cm.phasor(x,y['z'])
        level=abs(a)
        rows.append(dict(cycle=j,value_Vpk=level,margin_V=min(level-LO,HI-level),
                   real=a.real,imaginary=a.imag,samples=len(x)))
    return rows


class Reader:
    def __init__(self,sp,path,job):
        self.get,self.output,self.job=sp.vector,path,job
        self.t=None
        self.rows=None

    def __call__(self,name):
        raw=self.get(name)
        if name=='time':
            self.t=np.asarray(raw)
        elif name=='v(fx_return)':
            assert self.t is not None and self.rows is None
            self.rows=periods(self.t,np.asarray(raw),COUNT)
            print('cycle_values.py',len(self.rows),'levels captured',flush=True)
        return raw

    def save(self):
        assert self.rows is not None and len(self.rows)==COUNT
        meta=read(self.output)
        path=values(self.output)
        assert meta['job']==self.job and len(self.t)==meta['samples']
        data=dict(trace=sha(self.output),counter=sha(Path(__file__)),samples=meta['samples'],
            limits_Vpk=[LO,HI],rows=self.rows,release=False,hardware_verified=False,operation_authorized=False)
        path.write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')


def values(path):
    return path.with_name(path.stem+'-periods.json')


def verify(path):
    pack=read(values(path))
    assert pack['trace']==sha(path) and pack['counter']==sha(Path(__file__)) and pack['limits_Vpk']==[LO,HI]
    rows=pack['rows']
    assert len(rows)==COUNT and pack['samples']==read(path)['samples']
    assert all(j==r['cycle']and r['samples']>4500 and r['margin_V']==min(r['value_Vpk']-LO,HI-r['value_Vpk'])
               and abs(abs(complex(r['real'],r['imaginary']))-r['value_Vpk'])<1.e-11 for j,r in enumerate(rows,1))
    with np.load(path.with_suffix('.npz'),allow_pickle=False)as raw:
        for i in [*range(1,19),*range(COUNT-10,COUNT+1)]:
            window='start' if i<=18 else 'end'
            t=raw[window+'_t']
            x,y=cm.section(t,dict(v=raw[window+'_fx_return']),(i-1)/HZ,i/HZ)
            assert abs(abs(cm.phasor(x,y['v']))-rows[i-1]['value_Vpk'])<1.e-10
    return rows
