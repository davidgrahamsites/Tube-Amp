"""Project signed port powers and independent RMS paths on a board grid. No electrical model here."""
from pathlib import Path
from dataclasses import dataclass
import numpy as np
from scipy import sparse
from positions import E,sha,read,pcb
from assign import singles,series,split


def address(board,a):
    # One watt in a through-hole segment is shared between its two neighboring foil planes.
    barrel=a[:,0]>0
    layers=a[:,1].astype(int)
    x,y=(np.where(barrel,v,.5*(v+.5)) for v in (a[:,2],a[:,3]))
    i=board.index_at(layers,x,y)
    j=board.index_at(layers[barrel]+1,x[barrel],y[barrel]) if barrel.any() else []
    rows=np.concatenate([i,np.asarray(j,dtype=int)])
    assert min(rows)>=0
    return rows,barrel


def distribution(board,a):
    node,via=address(board,a)
    w=a[:,4:].copy()
    w[via]*=.5
    vals=np.concatenate((w,w[via]),axis=0)
    k,inds=np.unique(node,return_inverse=True)
    data=np.array([np.bincount(inds,weights=v,minlength=len(k)) for v in vals.T]).T
    return k,data,a[via,4:].sum(axis=0)


def path_table(row):
    a=[[0]+r for r in row['tile_W']]+[[1]+r for r in row['hole_W_by_layer']]
    out=np.asarray(a,dtype=float)
    assert len(out) and out[:,4].min()>=0
    # Preserve separate integrated barrel and foil totals even when small tiles were omitted.
    for i,total in [(1,row['hole_W']),(0,row['watts']-row['hole_W'])]:
        mask=out[:,0]==i
        old=out[mask,4].sum()
        assert abs(total-old)<max(.00051*row['watts'],1.e-14),(row['net'],total,old)
        if old>0:out[mask,4]*=total/old
    out[:,4]/=row['calculation_A']**2
    assert abs(out[:,4].sum()-row['mohm']*.001)<max(1.e-10,1.e-7*row['mohm'])
    return out


def weights(net,row,x,c):
    if row:
        z=np.array(x,dtype=float)
        assert len(z)==len(row['sinks'])
        s=np.outer(z,z)
        if net=='B_RECT' and z.any():
            # Both half cycles meet at the same output. Use the squared current at the charge input.
            v=c.wave['nodes']['cb506_rect']['rms']
            xy=.5*(v*v-z@z)
            assert abs(xy)<np.prod(abs(z))+1.e-10
            s[0,1]=s[1,0]=xy
        q=np.array([s[i,j] for i,j in row['elements']])
        p=float(np.sum(s*np.array(row['terminal_ohm'])))
        return q,p
    return np.array([0. if x is None else x*x]),None


@dataclass
class Offset:
    tag:str
    key:str
    path:dict
    part:dict
    start:int
    end:int
    via:np.ndarray


def clean(row):
    return {k:row[k] for k in ('net','allocated','grid_mm','source','sink','calculation_A','mohm','watts','hole_W','method')}


class Transfer:
    def __init__(self,model,coarse_ok=False):
        root=Path(__file__).resolve().parents[1]/'current'
        self.groups=[]
        nodes=[]
        cols=[]
        vals=[]
        self.plan={}
        count=0
        for tag,b in model.net.boards.items():
            f=read(E/(tag+'-foil.json'))
            port=read(E/(tag+'-ports.json'))
            assert port['reader_hash']==sha(root/'ports.py')
            assert all(v==sha(root/(k+'.py')) for k,v in port['code_hash'].items())
            assert f['tile_mm']==port['tile_mm']==.5
            assert f['pcb_hash']==port['pcb_hash']==sha(pcb(tag)) and f['revision']==port['revision']
            assert f['reader_hash']==sha(root/'foil.py') and f['adapter_hash']==sha(root/'adapter.py')
            q=f['groups']
            if tag!='reverb':
                path=E/(tag+'-plane.json')
                if path.exists():
                    fine=read(path)
                    assert fine['pcb_hash']==port['pcb_hash'] and fine['solver_hash']==sha(root/'plane.py')
                    q['GND']=fine['group']
                else:assert coarse_ok,'Need full return plane for '+tag
            self.plan[tag]=q['GND']['grid_mm']
            path=E/(tag+'-ports.npz')
            assert sha(path)==port['basis_file_hash']
            with np.load(path) as rows:
                assert set(rows.files)==set(port['groups'])<=set(q)
                for key,rec in q.items():
                    part=port['groups'].get(key)
                    if tag=='power' and key=='CTRL_RAW':
                        a=read(E/'power-enable.json')
                        u=E/'power-enable.npz'
                        assert a['ports_hash']==port['reader_hash'] and a['revision']==port['revision']
                        assert a['geometry_hash']==port['pcb_hash'] and sha(u)==a['basis_hash']
                        assert a['reader_hash']==sha(root/'enable.py')
                        part=a['group']
                        with np.load(u) as extra:table=extra[key]
                    else:table=rows[key] if part else path_table(rec)
                    k,data,via=distribution(b,table)
                    n=data.shape[1]
                    self.groups.append(Offset(tag,key,clean(rec),part,count,count+n,via))
                    r,t=np.nonzero(data)
                    nodes.append(k[r])
                    cols.append(t+count)
                    vals.append(data[r,t])
                    count+=n
            del f,q
        assert len(self.groups)==264
        A=sparse.csc_matrix((np.concatenate(vals),(np.concatenate(nodes),np.concatenate(cols))),shape=(model.net.size,count))
        self.matrix=A
        self.watt=np.ravel(A.sum(axis=0))

    def apply(self,case,fault=None):
        direct=series(case,fault)
        items=split(case,fault)
        coeff=np.zeros(len(self.watt))
        results={k:{} for k in self.plan}
        for o in self.groups:
            k=o.key
            ref=o.path
            if o.part:
                i=items[o.tag][k]
                m='charge covariance' if k=='B_RECT' else 'split ports'
                endpoints=dict(zip(o.part['sinks'],i,strict=True))
                ports=dict(anchor=o.part['anchor'],sinks_A=endpoints)
                current=case.wave['nodes']['cb506_rect']['rms'] if k=='B_RECT' else max(abs(sum(i)),max(map(abs,i)))
            else:
                current,m=singles(case,direct,o.tag,k,ref)
                i=current
                ports=dict(anchor=ref['source'],sinks_A={ref['sink']:i})
            if fault:
                # Deliberately isolate the stuck path. No other operating loads or device heating.
                if o.tag=='power' and k=='+12V':
                    i=[0.,fault['current_A'],0.,0.]
                    current=fault['current_A']
                    ports['sinks_A']=dict(zip(o.part['sinks'],i,strict=True))
                elif o.tag!='power' or k not in ('BRK_OUT','U5_FEED_MID','U5_FILTERED_IN','DUMP_D'):
                    i=[0.]*len(i) if o.part else None
                    current=None
                    ports=dict(anchor=ports['anchor'],sinks_A={})
                    m='not part of this fault'
            w,test=weights(k,o.part,i,case)
            coeff[o.start:o.end]=w
            p=float(self.watt[o.start:o.end]@w)
            via=float(o.via@w)
            if test is not None:assert abs(p-test)<max(1.e-10,1.e-4*p),(k,p,test)
            assert -1.e-11<=via<=p+1.e-11 and p>=-1.e-12,(k,p,via)
            v=results[o.tag][k]=dict(A=current,W=p if current is not None else None,hole_W=via if current is not None else None,
                     mode=m,path=ports,allocated=ref['allocated'],probe_A=ref['calculation_A'],
                     probe_source=ref['source'],probe_sink=ref['sink'],probe_mohm=ref['mohm'],
                     probe_W=ref['watts'],probe_grid_mm=ref['grid_mm'])
            if current is not None and ref['allocated']:
                v['ratio_to_probe']=current/v['probe_A']
                v['probe_at_load_mV']=current*ref['mohm']
        # The bridge pair solutions neglect only small overlap between reverse and forward currents.
        vec=self.matrix@coeff
        assert min(vec)>-1.e-10 and np.isfinite(vec).all(),min(vec)
        assert abs(sum(r['W'] or 0. for tag in results.values() for r in tag.values())-np.sum(vec))<1.e-10
        return coeff,results
