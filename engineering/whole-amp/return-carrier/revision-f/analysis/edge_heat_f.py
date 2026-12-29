"""Thermal bounds for the three F series parts. Model fixed powers, never an outage waveform."""
from pathlib import Path
import sys,json,gc
import thermal_f as t
from thermal_f import m,mat,read,sha,E
import numpy as np
PARTS=('R17','R18','R19')
MINIMUM=(9900.,494.01,494.01)
FORCED=(16.25,7.875,7.875)
TRANSFER=(0.,3.6245,3.6245)
FIX=m.HOME.parents[1]/'revision-b/transition-fix'
SHAPES=[(h,foil,air)for h in (1.,.5,.25,.125)for foil in ('nominal','thin')for air in ('open','restricted')]


def name(h,foil,air):
    return E/f'edge-{foil}-{air}-{h:g}.json'


def tag(h,foil,air):
    files=[Path(__file__),Path(t.__file__),Path(mat.plate.__file__),Path(mat.__file__),Path(t.core.__file__),
        m.BOARD,m.PROOF/'seal.json',E/f'material-{foil}.json',FIX/'edge.py',FIX/'park.py']
    return dict(board='T05-F',inputs={p.name:sha(p) for p in files},pitch_mm=h,foil=foil,cooling=air,
        lower_ohm=list(MINIMUM),forced_V=list(FORCED),transfer_V=list(TRANSFER),
        operation_authorized=False,release=False,hardware_verified=False,transient_captured=False)


def close(record,matrices):
    hot=record['max_C']-record['air_C']
    assert abs(hot-max(v['peak_K'] for v in record['points'].values()))<1.e-7
    assert min(v['mean_K']for v in record['points'].values())>0 and len(record['points'])==61
    assert abs(sum(record['faces_W'].values())-record['total_W'])<1.e-7 and record['max_residual_W']<1.e-8
    assert abs(record['total_W']-sum(record['powers_W']))<1.e-12
    assert abs(record['through'][0]['net_W']-record['faces_W']['back'])<1.e-7
    if matrices is not None:
        for key,reported in record['points'].items():
            pred=sum(p*r['points'][key]['mean_K']/r['total_W']for p,r in zip(record['powers_W'],matrices))
            assert abs(reported['mean_K']-pred)<1.e-6


def calc(work,h,foil,air):
    thin=foil=='thin'
    spec=mat.load(work,thin,h)
    grid=mat.common.solid.Grid.create('T05',spec,0)
    board,_,_=m.n.build(thin)
    parts=mat.terminals(board,grid)
    assert len(parts)==61
    model=mat.plate.Plate(spec,air,parts)
    def solve(powers):
        rhs=np.zeros(model.size)
        for part,power in zip(PARTS,powers,strict=True):
            ids,w=parts[part]
            np.add.at(rhs,ids,w*power)
        result,x,_,_=model.calculate(rhs)
        points={key:dict(peak_K=float(x[ids].max()),mean_K=float(x[ids]@w))for key,(ids,w) in parts.items()}
        return dict(**result,points=points,powers_W=list(map(float,powers)),air_C=model.air),x
    full=np.square(FORCED)/MINIMUM
    basis=[]
    estimate=np.zeros(model.size)
    for powers in np.diag(full):
        data,x=solve(powers)
        basis.append(data)
        estimate+=x
    check,x=solve(full)
    err=float(np.max(abs(estimate-x)))
    assert err<1.e-6
    lower,_=solve(np.square(TRANSFER)/MINIMUM)
    return dict(separate=basis,artificial_sum=check,transfer_pair=lower,superposition_K=err)


def verify(data):
    for a,row in enumerate(data['separate']):
        close(row,None)
        assert np.allclose(row['powers_W'],np.diag(np.square(FORCED)/MINIMUM)[a],rtol=1.e-11,atol=1.e-18)
    for key,v in [('artificial_sum',FORCED),('transfer_pair',TRANSFER)]:
        x=data[key]
        close(x,data['separate'])
        assert np.allclose(x['powers_W'],np.square(v)/MINIMUM,rtol=1.e-11,atol=1.e-18)
    assert data['superposition_K']<1.e-6
    g=np.array([[entry['points'][r]['mean_K']/entry['total_W']for r in PARTS]for entry in data['separate']])
    assert np.max(abs(g-g.T))<1.e-5 and np.linalg.eigvalsh((g+g.T)/2).min()>0.


def run(work,selected,check):
    with t.adapted():
        for h,foil,air in SHAPES:
            if h not in selected:continue
            path=name(h,foil,air)
            signature=tag(h,foil,air)
            if not check:
                data=calc(work,h,foil,air)
                verify(data)
                path.write_text(json.dumps(dict(signature=signature,data=data),allow_nan=False,separators=(',',':'))+'\n')
            book=read(path)
            assert book['signature']==signature
            verify(book['data'])
            x=book['data']['transfer_pair']
            print('edge_heat_f.py',path.stem,round(x['max_C']-x['air_C'],6),'checked'if check else 'saved',flush=True)
            gc.collect()


if __name__=='__main__':
    assert __debug__
    tests={float(x)for x in sys.argv[2:] if x!='--check'}
    assert tests and tests<={k[0]for k in SHAPES}
    run(m.Cache(sys.argv[1]),tests,'--check'in sys.argv)
