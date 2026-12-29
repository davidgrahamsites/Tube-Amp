"""Resolve selected plane returns with a fine grid and two insulating cut boundaries."""
from pathlib import Path
import json
import sys
import numpy as np
from loopviz.solver.network import build_network,TerminalSpec
from loopviz.solver.dc import solve_network
from adapter import actual,finish,ROOT,E,read,sha,pcb,settings,version
from dissipation import loss,BARREL
from foil import tiles,CONTROL,TILE


def region(b,tag,a,bpin,radius,step):
    ends=[]
    for p in (a,bpin):
        pads=b.find_pads(*p.split('.'))
        assert len(pads)==1 and pads[0].net=='GND'
        ends.append(TerminalSpec(p,pads))
    x1,x2=sorted(p.pads[0].x for p in ends)
    y1,y2=sorted(p.pads[0].y for p in ends)
    w=(x1-radius,y1-radius,x2+radius,y2+radius)
    amp=.01
    nw=build_network(b,{'GND'},ends,settings(amp,step,15),window=w)
    print('ground.py',tag,radius,step,nw.n_nodes,nw.warnings,flush=True)
    assert not nw.warnings
    src,snk=(nw.terminals[k] for k in (a,bpin))
    sol,groups=solve_network(nw,{src:amp,snk:-amp},snk,direct_max=150000)
    assert groups[src]==groups[snk] and sol.stats.residual<1.e-6
    res=float(sol.v[src]/amp)
    p=loss(nw,sol)
    assert abs(p.sum()-res*amp**2)<res*amp**2*1.e-5
    fx,bx=tiles(nw,p)
    return dict(net='GND',method='selected',source=a,sink=bpin,radius_mm=radius,bounds=w,allocated=False,
          grid_mm=step,mohm=1000*res,watts=float(p.sum()),hole_W=float(p[nw.kind==BARREL].sum()),
          residual=sol.stats.residual,calculation_A=amp,tile_W=fx,hole_W_by_layer=bx,warnings=nw.warnings)


def run(tag,folder):
    a,p=CONTROL[tag]['GND']
    initial=read(E/(tag+'-foil.json'))
    filehash=sha(pcb(tag))
    assert filehash==initial['pcb_hash'] and version()==initial['revision'] and initial['tile_mm']==TILE
    base=initial['groups']['GND']
    cases=[{k:base[k] for k in ['grid_mm','mohm','residual','warnings']}]
    b=finish(actual(tag))
    for edge,step in [(24.,.075),(48.,.075)]:
        key=folder/f'plane-{tag}-{edge}-{step}.json'
        stamp=[filehash,sha(Path(__file__)),sha(ROOT/'foil.py'),a,p,edge,step]
        c=read(key) if key.is_file() else {}
        if c.get('stamp')!=stamp:
            answer=region(b,tag,a,p,edge,step)
            c=dict(stamp=stamp,result=answer)
            key.write_text(json.dumps(c,separators=(',',':'),allow_nan=False))
        result=c['result']
        cases.append({k:v for k,v in result.items() if k not in ['tile_W','hole_W_by_layer']})
        print('ground',tag,edge,step,result['mohm'],flush=True)
    data=dict(tag=tag,pcb_hash=filehash,revision=initial['revision'],reader_hash=sha(Path(__file__)),
        radius_change_percent=100*(cases[-1]['mohm']/cases[-2]['mohm']-1),
        vs_whole_percent=100*(cases[-1]['mohm']/cases[0]['mohm']-1),
        cases=cases,group=result,release=False,hardware_verified=False)
    assert filehash==sha(pcb(tag))
    print('change percent',data['radius_change_percent'],data['vs_whole_percent'])
    (E/(tag+'-ground.json')).write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':run(sys.argv[1],Path(sys.argv[2]))
