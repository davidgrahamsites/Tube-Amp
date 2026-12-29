"""Compare the bridge-side input copper using geometric reflection and independently refined DC grids."""
from pathlib import Path
import sys,json
from shapely import union_all
from shapely.affinity import scale
import model_f as m
from model_f import read,E,sha,BOARD,base
PITCH=(.0625,.04,.025,.02,.01)
OUT=E/'pair.json'


def inspect(thin):
    label='thin'if thin else 'nominal'
    b,names,pins=m.build(thin)
    pri=E/('signal-'+label+'.json')
    data=read(pri)
    assert data['board']==sha(BOARD)
    pads=list(b.pads())
    def path(name):
        assert not any(v.net==names[name]for v in b.vias)
        signals=[q.geom for q in b.tracks if q.net==names[name]]
        assert len(signals)==3
        return [union_all(signals),*[next(p.geom for p in pads if p.ref+'.'+p.number==ref) for ref in sorted(pins[name])]]
    left,right=map(path,('LINP','LINN'))
    axis=65.+(32.975+33.625)/2
    areas=[scale(a,xfact=1,yfact=-1,origin=(0.,axis)).symmetric_difference(z).area for a,z in zip(left,right)]
    assert max(areas)<1.e-9,areas
    rows=[]
    for h in PITCH:
        values=[]
        for key in ('LINP','LINN'):
            stats,cells=base.ports.response(b,names[key],sorted(pins[key]),h)
            value=stats['terminal_ohm'][0][0]
            assert abs(value-cells[:,4].sum())<1.e-9
            if h in PITCH[:2]:
                field='coarse_ohm'if h==.0625 else 'terminal_ohm'
                assert abs(data['groups'][key][field][0][0]-value)<1.e-12
            values.append(value)
        rows.append(dict(h_mm=h,LINP_ohm=values[0],LINN_ohm=values[1],delta_ohm=values[0]-values[1]))
        print('pair_f.py',label,h,*[1000*v for v in values],flush=True)
    return dict(reference_sha=sha(pri),axis_y_mm=axis,symmetric_difference_mm2=areas,rows=rows)


def run(check):
    with m.native():
        data={tag:inspect(tag=='thin')for tag in ('nominal','thin')}
    doc=dict(inputs={p.name:sha(p)for p in (BOARD,Path(__file__),Path(m.__file__),Path(base.ports.__file__))},
        loopviz=base.version(),data=data,reference_C=80,ac_test=False,hardware_verified=False,
        operation_authorized=False,release=False)
    if not check:OUT.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
    assert read(OUT)==doc


if __name__=='__main__':
    assert __debug__
    run('--check' in sys.argv)
