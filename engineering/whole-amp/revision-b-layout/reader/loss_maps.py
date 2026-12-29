"""Pack the solved copper heat maps without changing the test currents. Include plated hole contributions."""
from pathlib import Path
from base64 import b64encode
import sys
import json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'heat'))
from positions import E,read,sha,pcb,NAMES,geometry
from transfer import path_table
from solved_routes import selected


def table(a):
    # Each deposited amount belongs to a 0.5 mm square at one foil depth.
    # Split a plated hole segment equally between adjacent sheets.
    z,x,y=a[:,1:4].T.copy()
    w=a[:,4].copy()
    vertical=a[:,0]>0
    x[vertical]=np.floor(x[vertical]*2)
    y[vertical]=np.floor(y[vertical]*2)
    w[vertical]*=.5
    key=(z*256+y)*1024+x
    assert np.all((x>=0)&(x<1024)&(y>=0)&(y<256)&(z>=0)&(z<8))
    key=key.astype(np.int32)
    ids=np.r_[key,key[vertical]+256*1024]
    weight=np.r_[w,w[vertical]]
    keys,sel=np.unique(ids,return_inverse=True)
    watts=np.bincount(sel.ravel(),weights=weight)
    assert min(watts)>=0 and abs(sum(watts)-sum(a[:,4]))<1.e-10
    q=np.empty(len(watts),dtype=[('slot','<u4'),('ohm','<f4')])
    q['slot']=keys
    q['ohm']=watts
    assert abs(q['ohm'].astype(float).sum()-sum(watts))<1.e-7*sum(watts)
    d=b64encode(q.tobytes()).decode('ascii')
    return d,keys,watts


def export(folder=E,dev=False):
    out={}
    names={}
    keyset={}
    for name in NAMES:
        shape=geometry(name)
        first=selected(name,keyset,dev)
        groups=first['groups']
        rows={}
        seen={net for p in shape.values() for num,net,*_ in p['pads'] if net}
        assert seen=={q['net'] for q in groups.values()}
        for k,q in groups.items():
            data,indices,loss=table(path_table(q))
            layers=np.bincount(indices//(1024*256),weights=loss,minlength={'main':6,'power':8,'reverb':4}[name])
            assert len(layers)=={'main':6,'power':8,'reverb':4}[name]
            assert abs(layers.sum()*q['calculation_A']**2-q['watts'])<max(1.e-12,1.e-7*q['watts'])
            rows[k]=dict(net=q['net'],amp=q['calculation_A'],mohm=q['mohm'],wall_W=q['hole_W'],step=q['grid_mm'],
                start=q['source'],end=q['sink'],assigned=q['allocated'],warning=q.get('warnings',[]),
                count=len(indices),row=data,peak_ohm=float(max(loss)),layers_ohm=layers.tolist())
        out[name]=rows
        names[name]=first['pcb_hash']
        print('loss_maps.py',name,len(seen),len(rows),sum(v['count'] for v in rows.values()),flush=True)
    assert sum(len(v) for v in out.values())==264
    payload=dict(boards=out,inputs=keyset,source=names,tile_mm=.5,reader=sha(Path(__file__)),
            engineering_trial=dev,hardware_verified=False,release=False)
    fn=folder/'loss-map.js'
    assert not dev or folder.resolve()!=E.resolve()
    fn.write_text('window.B1_LOSS='+json.dumps(payload,separators=(',',':'),allow_nan=False)+';\n')
    print(fn,fn.stat().st_size,flush=True)


if __name__=='__main__':
    if len(sys.argv)>1:export(Path(sys.argv[1]),True)
    else:export()
