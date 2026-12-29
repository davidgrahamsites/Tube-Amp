"""Encode only solved heat fields. Preserve signs, layer assignments, mask and pin-current units."""
from pathlib import Path
import sys,json,base64
import numpy as np
from sources import E,G,read,sha,PCB,OFF
import plate_case as plate

def encode(a):
    valid=np.isfinite(a)
    unit=max(np.max(abs(a[valid]))/32765,1.e-15)
    r=np.rint(np.where(valid,a,0.)/unit).astype('<i2')
    r[~valid]=-32768
    assert np.max(abs(r[valid].astype(float)*unit-a[valid]))<=unit*.50001
    return [float(unit),base64.b64encode(r.tobytes()).decode()]


def vector(a,axis):
    pads=[(0,0)]*a.ndim
    pads[axis]=(1,1)
    x=np.pad(a,pads)
    return (np.take(x,np.arange(x.shape[axis]-1),axis=axis)+np.take(x,np.arange(1,x.shape[axis]),axis=axis))*.5


def field(work):
    heat=read(E/'heat.json')
    current=read(E/'current.json')
    assert heat['inputs']==plate.keys()and current['layout']==sha(PCB)
    assert not heat['release']and not current['release']
    flow={}
    for name,v in heat['mode'].items():
        path=work/('plate-'+name+'.npz')
        assert sha(path)==v['fields_hash']
        with np.load(path,allow_pickle=False)as z:
            east=vector(z['east_W'],2)
            south=vector(z['south_W'],1)
            temp=z['temp_C']
            assert temp.shape==east.shape==south.shape==(8,128,216)
            values=[]
            for i in range(8):
                values.append(dict(t=encode(temp[i]),x=encode(east[i]*1.e3),y=encode(south[i]*1.e3),
                    z=encode(z['through_W'][i]*1.e3)if i<7 else None))
        flow[name]=dict(grids=values,peaks=v['layers'],air=v['air_C'],levels=v['between_layers'],
            sinks=v['removed_W'],lands={k:t['peak_C']for k,t in v['lands'].items()})
    # Sparse nonzero copper tiles remain lossless apart from decimal rounding in JavaScript.
    copper={}
    total=np.zeros((8,128,216))
    for k,row in current['signals'].items():
        path=work/(k+'.npz')
        assert row['cache_sha256']==sha(path)
        with np.load(path,allow_pickle=False)as f:tiles=f['cells']
        total+=tiles
        assert abs(tiles.sum()-row['terminal_W'])<max(1.e-12,row['terminal_W']*1.e-6)
        ids=np.flatnonzero(tiles>0)
        entries=dict(index=ids.tolist(),microwatts=(tiles.ravel()[ids]*1.e6).tolist())
        copper[k]=dict(**entries,amps=row['rms_A'],watts=row['sheet_and_barrel_W'],via=row['barrel_W'])
    assert abs(total.sum()-heat['copper_W'])<1.e-10
    return dict(board=sha(PCB),pitch=heat['step_mm'],parts=heat['power_W'],modes=flow,foil=copper,
        missing=current['missing'],total=heat['total_W'],copper_W=heat['copper_W'],**OFF)


if __name__=='__main__':
    assert __debug__
    obj=field(Path(sys.argv[1])/'carrier-g')
    out=E/'display.js'
    body='window.ThermalG='+json.dumps(obj,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False)+';\n'
    if '--check'in sys.argv:assert out.read_text()==body
    else:out.write_text(body)
    print('export_case.py',len(obj['modes']),len(obj['foil']),len(obj['missing']),len(body))
