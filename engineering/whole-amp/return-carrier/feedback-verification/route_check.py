"""Extract local H trace resistance with one pad-pair excitation at a time."""
from pathlib import Path
import sys,json,math,hashlib
HERE=Path(__file__).resolve().parent
H=HERE.parent/'feedback-layout'
LAYOUT=HERE.parents[1]/'revision-b-layout'
sys.path.insert(0,str(LAYOUT/'current'))
from adapter import version,load_board,settings,solve_two_terminal,finish,RHO
PCB=H/'board/T05_Return.kicad_pcb'
OUT=HERE/'evidence/trace.json'
PAIRS=(('EQMID','U1.7','R219.1'),('FB','R219.2','U1.6'),('FB','U1.6','R220.1'),('COMP','R220.2','C148.1'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def solve():
    manifest=H/'evidence/seal.json'
    seal=json.loads(manifest.read_bytes())
    assert seal['files'][PCB.name]==sha(PCB) and seal['revision']=='T05-H'
    b=load_board(PCB)
    assert not b.warnings and not b.stackup.defaults_used
    assert len(b.tracks)==1868 and len(b.vias)==501
    assert len(b.copper_layers)==8
    rows=[]
    for name,board in [('drawn',b),('thin',finish(b))]:
        thick=[x.thickness_mm for x in board.stackup.copper]
        assert thick[0]==thick[-1] and thick[0] in (.070,.060)
        for net,u,v in PAIRS:
            pads=[board.find_pads(*x.split('.')) for x in (u,v)]
            assert all(len(g)==1 and g[0].net.split('/')[-1]==net for g in pads)
            samples=[]
            for grid in (.05,.025):
                r,mesh,sol=solve_two_terminal(board,[u],[v],settings(.001,grid,15))
                assert not mesh.warnings,mesh.warnings
                residual=float(sol.stats.residual)
                heat=float((mesh.g*(sol.v[mesh.a]-sol.v[mesh.b])**2).sum())
                error=abs(heat/(r*1e-6)-1)
                assert 0<r<.1 and residual<1e-6 and error<1e-6
                samples.append(dict(cell_mm=grid,unknowns=int(mesh.n_nodes),resistance_mohm=1000*r,
                     residual=residual,relative_energy_error=error))
            change=100*(samples[1]['resistance_mohm']/samples[0]['resistance_mohm']-1)
            rows.append(dict(case=name,net=net,source=u,sink=v,foil_mm=thick,samples=samples,grid_change_percent=change))
            print(name,u,v,round(1000*r,5),round(change,4),flush=True)
    assert sha(PCB)==seal['files'][PCB.name]
    return dict(inputs={p.name:sha(p) for p in (Path(__file__),PCB,manifest,LAYOUT/'current/adapter.py')},
       loopviz=version(),resistivity_ohm_mm2_per_m=RHO,temperature_C=80,calculation_A=.001,plating_um=15,
       notes='One selected net at a time. Thin uses 80% width, 60 um outer foil. No external return, contact or AC impedance. Current is a probe, not a load.',
       paths=rows,hardware_verified=False,release=False)
if __name__=='__main__':
    assert __debug__
    q=solve()
    if '--check' in sys.argv:
        a=json.loads(OUT.read_bytes())
        assert {k:v for k,v in q.items() if k!='paths'}=={k:v for k,v in a.items() if k!='paths'}
        assert len(a['paths'])==len(q['paths'])==8
        for t,r in zip(q['paths'],a['paths']):
            for k in ('case','net','source','sink','foil_mm'):assert t[k]==r[k]
            assert len(r['samples'])==2
            for m,n in zip(t['samples'],r['samples']):
                assert m['unknowns']==n['unknowns'] and m['cell_mm']==n['cell_mm']
                assert math.isclose(m['resistance_mohm'],n['resistance_mohm'],rel_tol=1e-6)
    else:OUT.write_text(json.dumps(q,indent=2,allow_nan=False)+'\n')
