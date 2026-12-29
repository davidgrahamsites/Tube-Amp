"""Read only the sealed T05-C front copper and check the backing plane."""
from pathlib import Path
from collections import defaultdict
import sys
import numpy as np
import shapely as sh
import sexpdata as sx

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'revision-c/analysis'))
import model_c as native

PORTS=('DIV','SUM_LP','LP_IN')
OTHER=('ACIN','GND','EQMID','EQ_OUT','MID_RAW','BENCH_15V')
NODES=PORTS+OTHER
PINS={'DIV':'pad','SUM_LP':'sumlp','LP_IN':'pluslp','ACIN':'acin','GND':'0','EQMID':'eqmid',
      'EQ_OUT':'eq2_out','MID_RAW':'eqref','BENCH_15V':'eqv'}


def item(x,n):
    k,=[z for z in x if isinstance(z,list) and str(z[0])==n]
    return k


def layers():
    raw=sx.loads(native.BOARD.read_text())
    seq=[row for row in item(item(raw,'setup'),'stackup') if isinstance(row,list) and str(row[0])=='layer']
    i=[row[1] for row in seq].index('F.Cu')
    s=seq[i-1:i+3]
    assert [k[1] for k in s]==['F.Mask','F.Cu','dielectric 1','In1.Cu']
    dims=[item(k,'thickness')[1] for k in s]
    assert dims==[.01,.07,.2,.018] and item(s[2],'epsilon_r')[1]==4.5
    return dict(mask_mm=dims[0],foil_mm=dims[1],gap_mm=dims[2],inner_mm=dims[3],er=4.5)


def extract():
    intent=native.identify()
    assert intent['C9']['pins']=={'1':'LP_IN','2':'EQMID'}
    assert set(intent['C6']['pins'].values())=={'SUM_LP','EQ_OUT'}
    b=native.base.geom.prepare(native.BOARD,False)
    planes=[(layer,z.net,p) for z in b.zones for layer,p in z.fills.items()]
    assert not any(k=='F.Cu' for k,_,p in planes)
    gnd,=[p for k,n,p in planes if k=='In1.Cu' and n=='GND']
    nets=defaultdict(list)
    for t in [*b.pads(),*b.tracks,*b.vias]:
        if 'F.Cu' in getattr(t,'layers',[getattr(t,'layer',None)]):
            nets[t.net.rsplit('/',1)[-1]].append(t.geom)
    assert not any(t.net.rsplit('/',1)[-1] in PORTS for t in b.vias)
    geom={k:sh.union_all(v) for k,v in nets.items()}
    for f in geom.values():
        sh.prepare(f)
    return geom,gnd,layers()


def grid(src,pitch=.05,shift=(0.,0.),large=False):
    geom,gnd,stack=src
    x0,y0,x1,y1=(108.,80.,128.,110.) if large else (109.,82.,128.,109.)
    nx,ny=round((x1-x0)/pitch),round((y1-y0)/pitch)
    assert np.allclose([nx*pitch,ny*pitch],[x1-x0,y1-y0],rtol=0,atol=1e-10)
    x0+=pitch*shift[0]
    y0+=pitch*shift[1]
    domain=sh.box(x0,y0,x0+pitch*nx,y0+pitch*ny)
    assert gnd.covers(domain) and all(domain.contains(geom[k]) for k in PORTS)
    local=set(k for k,v in geom.items() if v.intersects(domain))
    assert local<=set(NODES),local-set(NODES)
    fields=np.zeros((ny,nx),np.int16)
    x=x0+(np.arange(nx)+.5)*pitch
    y=y0+(np.arange(ny)+.5)*pitch
    for i,k in enumerate(NODES,1):
        take=sh.contains_xy(geom[k],x[None,:],y[:,None])
        assert not fields[take].any()
        fields[take]=i
    return fields,dict(pitch_mm=pitch,shift_cells=list(shift),window_mm=list(domain.bounds),stack=stack,
            plane_covers_window=True,port_area_mm2={k:float(geom[k].area) for k in PORTS},
            raster_mm2={k:float(np.count_nonzero(fields==i)*pitch**2) for i,k in enumerate(PORTS,1)})
