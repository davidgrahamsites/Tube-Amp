"""Compare the R22 cathode branch and two trial return paths on the refilled Main candidate."""
from pathlib import Path
import sys
import numpy as np
from loopviz.solver.network import build_network,TerminalSpec
from loopviz.solver.dc import solve_network
from adapter import finish,actual,load_board,settings,dump,read,sha,pcb,version,E
from ports import response
from dissipation import loss,BARREL

SUPPLY='J1003.6'
REFS=('R22','R145')
RETURN='JM903.2'


def weight(resistance,I,shares):
    matrix=np.asarray(resistance)
    i=np.array(shares)*I
    assert abs(i.sum()-I)<1e-11
    return dict(branch_A=i.tolist(),W=float(i@matrix@i),drop_V=(matrix@i).tolist())


def plane(board,labels,split,I,h,radius):
    ends=[]
    for name in labels:
        pads=board.find_pads(*name.split('.'))
        assert len(pads)==1 and pads[0].net=='GND'
        ends.append(TerminalSpec(name,pads))
    x=[t.pads[0].x for t in ends]
    y=[t.pads[0].y for t in ends]
    w=(min(x)-radius,min(y)-radius,max(x)+radius,max(y)+radius)
    net=build_network(board,{'GND'},ends,settings(I,h,15),window=w)
    assert not net.warnings,net.warnings
    idx=[net.terminals[n] for n in labels]
    assert len(idx)==len(set(idx))
    flow=dict(zip(idx,[I,*[-I*f for f in split]],strict=True))
    assert abs(sum(flow.values()))<1.e-12
    out,group=solve_network(net,flow,idx[0],direct_max=180000)
    assert len({group[k] for k in flow})==1
    assert out.stats.residual<1e-6
    heat=loss(net,out)
    check=sum(out.v[k]*x for k,x in flow.items())
    assert abs(heat.sum()-check)<max(1e-14,check*1e-5)
    return dict(anchor=labels[0],ends=labels[1:],step_mm=h,radius_mm=radius,nodes=net.n_nodes,
                residual=out.stats.residual,window_mm=w,W=float(heat.sum()),
                mOhm=float(1000*heat.sum()/I**2),hole_W=float(heat[net.kind==BARREL].sum()))


def solve(folder):
    receipt=read(folder/'main-split.json')
    path=folder/'main-split.kicad_pcb'
    assert not any(receipt['native'].values()) and receipt['source']==sha(pcb('main'))
    assert receipt['pcb']==sha(path) and receipt['ref']==REFS[1]
    drive=E/'loss-drive-220-64.json'
    q=read(drive)['windows'][-1]['cards']['R22']
    assert q['nodes']==['dr_cf','0'] and float(q['value'])==1e5
    i=q['rms_A']
    assert abs(i*i*1.e5-q['mean_W'])<1e-10
    rows=[]
    for label,board,pins,shares in (('B1',actual('main'),REFS[:1],[1.]),('split',load_board(path),REFS,[.5,.5])):
        b=finish(board)
        supply=[SUPPLY,*[r+'.1' for r in pins]]
        signals=[]
        for h in (.075,.05):
            res,_=response(b,'DR_CF',supply,h)
            res.update(weight(res['terminal_ohm'],i,shares))
            signals.append(res)
            print('split_path.py',label,h,'supply',res['W'],flush=True)
        loops=[]
        # Selected endpoints only. These do not identify the actual split of ground current.
        for h,r in ((.078,7.),(.06,7.),(.078,13.)):
            t=plane(b,[RETURN,*[k+'.2' for k in pins]],shares,i,h,r)
            loops.append(t)
            print('split_path.py',label,h,r,'plane',t['W'],flush=True)
        rows.append(dict(label=label,rms_A=i,branches=signals,return_trials=loops))
    out=dict(hardware_verified=False,release=False,source=receipt['source'],trial=receipt['pcb'],reader=sha(Path(__file__)),
          drive=sha(drive),loopviz=version(),rows=rows,
          note='Use the R22 fraction alone. Keep the coupling capacitor and tone branch open for this superposition test. JM903 pin 2 is a ground return sensitivity. Use all DR_CF copper, 15 µm barrel wall and the stated ground windows. Do not add to the simultaneous whole-board budget.')
    dump(E/'split-current.json',out)


if __name__=='__main__':solve(Path(sys.argv[1]))
