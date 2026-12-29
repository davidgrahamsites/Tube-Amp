"""Measure common impedance against the bias pads without changing a Power drawing."""
from pathlib import Path
import hashlib,json,sys,tempfile
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path[:0]=[str(BASE/"current"),str(BASE/"can-performance")]
import plane
from adapter import load_board,finish,settings,version
from ground_store import storage
from loopviz.solver.network import build_network,TerminalSpec
import numpy as np

FILES={'mated':'installed-heat/evidence/power-ground.json','film':'film-heat/evidence/ground.json','direct':'direct-return/evidence/ground.json'}
PORTS=['J1107.1','C29.2','R503.2','R440.2']
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def source(tag,mm):
    pcb=BASE/(tag+'-review')/'power/PowerControl_B.kicad_pcb'
    ref=json.loads((BASE/FILES[tag]).read_bytes())
    assert sha(pcb)==ref["pcb_hash"]
    return pcb,dict(layout=tag,board=sha(pcb),grid_mm=mm,ports=PORTS,solver=version(),script=sha(Path(__file__)),
                    adapter=sha(BASE/'current/adapter.py'),plane=sha(BASE/'current/plane.py'),operating_current=False,hardware_verified=False)

def run(tag,mm,check):
    out=HERE/'evidence'/f'{tag}-{int(round(mm*1000))}.json'
    pcb,head=source(tag,mm)
    if check:
        old=json.loads(out.read_text())
        assert all(old[k]==v for k,v in head.items())
        assert old['residual']<1e-6 and old['energy_error']<1e-6
        return
    b=load_board(pcb)
    assert not b.warnings and not b.stackup.defaults_used
    b=finish(b)
    terms=[TerminalSpec(k,b.find_pads(*k.split('.'))) for k in PORTS]
    i=.01
    with storage(Path(tempfile.gettempdir())):
        g=build_network(b,{'GND'},terms,settings(i,mm,15))
        print('bias_plane.py',tag,mm,g.n_nodes,g.warnings,flush=True)
        plane.compact(g)
        a,c,x,y=[g.terminals[k] for k in PORTS]
        v,res=plane.solve(g,a,c,i)
        power=float((g.g*(v[g.a]-v[g.b])**2).sum())
        err=abs(power/float((v[a]-v[c])*i)-1)
        result=dict(**head,nodes=int(g.n_nodes),amps=i,warnings=g.warnings,residual=res,energy_error=err,
            source_mohm=1000*(v[a]-v[c])/i,transfer_mohm=1000*(v[x]-v[y])/i,
            relative_to_C29_mohm={k:1000*(v[g.terminals[k]]-v[c])/i for k in PORTS})
        assert err<1.e-6 and res<1.e-6 and head['board']==sha(pcb)
        out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
        print(tag,mm,result['source_mohm'],result['transfer_mohm'],flush=True)
if __name__=='__main__':
    assert __debug__
    run(sys.argv[1],float(sys.argv[2]),'--check' in sys.argv)
