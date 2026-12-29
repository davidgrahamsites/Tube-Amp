"""Compare the same three DB_CH terminal pairs. Unit-current tests only, no load change."""
from pathlib import Path
from itertools import combinations
from tempfile import TemporaryDirectory
import json
import sys
import board
import button_path
from board import HERE,L,digest,read

sys.path.insert(0,str(L/'current'))
import adapter
import foil

FILES=[L/'clearance/evidence/power-foil.json',Path(button_path.__file__),Path(__file__),
       Path(adapter.__file__),Path(foil.__file__),L/'current/dissipation.py']
REPORT=HERE/'evidence/button-current.json'
POINTS=['C301.1','R303.2','R304.1']
GRIDS=(.075,.05,.025)


def identity():
    return {str(k.relative_to(L)):digest(k)for k in FILES}


def terminal(key,model,a,b,step):
    test=(key,a,b,'DB_CH',.01,step,None,'probe')
    z=foil.analyze('power',model,test)
    assert z['residual']<1.e-6 and not z['warnings']
    assert abs(z['watts']-z['mohm']*1.e-7)<1.e-11
    print('button_loss.py',step,a,b,key,z['mohm'],flush=True)
    return {k:z[k]for k in ('mohm','watts','hole_W','residual','warnings')}


def calculate():
    d=board.Board('power')
    old=read(FILES[0])
    version=adapter.version()
    assert old['revision']==version and old['pcb_hash']==d.xy['pcb_hash']
    base=old['groups']['DB_CH']
    assert base['source']==POINTS[0]and base['sink']==POINTS[1]and not base['allocated']
    with TemporaryDirectory(dir=HERE,prefix='.dc-') as loc:
        source=d.files[0]
        trial=Path(loc)/source.name
        trial.write_text(button_path.draw(source.read_text()))
        models=[adapter.finish(adapter.load_board(f))for f in [source,trial]]
    for m,nt,nv in zip(models,[7,6],[2,1],strict=True):
        assert sum(t.net=='DB_CH' for t in m.tracks)==nt
        assert sum(t.net=='DB_CH' for t in m.vias)==nv
        assert not any(z.net=='DB_CH'for z in m.zones+m.arcs)
    out=[]
    for step in GRIDS:
        for a,b in combinations(POINTS,2):
            old,new=[terminal(key,m,a,b,step)for key,m in zip(('current','one_via'),models,strict=True)]
            if step==GRIDS[0] and (a,b)==tuple(POINTS[:2]):
                assert abs(old['mohm']-base['mohm'])<1.e-6
            out.append(dict(ends=[a,b],grid_mm=step,current=old,one_via=new,
                        change_mohm=new['mohm']-old['mohm']))
    return dict(source=identity(),board=d.xy['pcb_hash'],revision=version,probe_A=.01,sample=out,
                assumption='80 C reduced foil. One two-terminal path at a time. Leave the third terminal floating.',
                release=False,hardware_verified=False)


def check():
    data=read(REPORT)
    assert data['source']==identity() and data['board']==read(FILES[0])['pcb_hash']
    assert not data['release'] and not data['hardware_verified']
    assert len(data['sample'])==len(GRIDS)*3
    return data


if __name__=='__main__':
    if '--run'in sys.argv:
        REPORT.write_text(json.dumps(calculate(),indent=1,allow_nan=False)+'\n')
    check()
