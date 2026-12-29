"""Test the actual two bias capacitor grounds on the later wide-feed board."""
from pathlib import Path
import sys,json,tempfile
import solve_plane as mesh
import compare
from loopviz.solver.network import build_network,TerminalSpec
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
PORTS=mesh.PORTS+['C27.1','C440.1','JP026.2','J1102.2']
PCB=BASE/'audio-review/power/PowerControl_B.kicad_pcb'
E=HERE/'evidence'
SEALED=BASE/'direct-return/evidence/comparison.json'
def head():
    seals={q['audio']['power_hash'] for q in compare.read(SEALED)['rows'].values()}
    assert seals=={mesh.sha(PCB)}
    return dict(board=mesh.sha(PCB),layout='audio',grid_mm=.15,ports=PORTS,solver=mesh.version(),
        sha256={p.name:mesh.sha(p) for p in (Path(__file__),Path(mesh.__file__),Path(compare.__file__),SEALED,
               BASE/'current/adapter.py',BASE/'current/plane.py')},hardware_verified=False,release=False)
def solve():
    b=mesh.load_board(PCB)
    assert not b.warnings and not b.stackup.defaults_used
    terms=[TerminalSpec(k,b.find_pads(*k.split('.'))) for k in PORTS]
    b=mesh.finish(b)
    amps=.01
    with mesh.storage(Path(tempfile.gettempdir())):
        g=build_network(b,{'GND'},terms,mesh.settings(amps,.15,15))
        print('capacitors.py',g.n_nodes,g.warnings,flush=True)
        mesh.plane.compact(g)
        a,c=[g.terminals[k] for k in PORTS[:2]]
        v,res=mesh.plane.solve(g,a,c,amps)
        heat=float((g.g*(v[g.a]-v[g.b])**2).sum())
        return dict(nodes=int(g.n_nodes),warnings=g.warnings,amps=amps,residual=res,
           energy_error=abs(heat/float((v[a]-v[c])*amps)-1),
           relative_to_C29_uohm={k:1e6*(v[g.terminals[k]]-v[c])/amps for k in PORTS})
def analyze(m):
    assert m['residual']<1.e-6 and m['energy_error']<1.e-6
    z=m['relative_to_C29_uohm']
    # On state shorts the diode. Off state removes the paths upstream of the diode.
    # Freeze capacitor voltage, not the ground below either capacitor. Assume open grid loads.
    y={'R440.2':1/2.09e6,'C440.1':1/1e5}
    modes={'off':y,'on':{**y,'C27.1':1/22e3,'R503.2':1/54e3}}
    coeff={}
    for name,terms in modes.items():
        q=sum(z[k]*a for k,a in terms.items())/sum(terms.values())
        assert abs(sum(a*(q-z[k]) for k,a in terms.items()))<1.e-15
        coeff[name]=dict(grid_uohm=q,weight={k:a/sum(terms.values()) for k,a in terms.items()})
    currents=compare.currents()
    rows={}
    for f,d in currents.items():
        a=d['center_A']
        ac=(a['rms_A']**2-a['mean_A']**2)**.5
        rows[f]=dict(ac_A=ac,conditional_bias_ac_uVrms={k:{mode:abs(q['grid_uohm']-z[k])*ac
             for mode,q in coeff.items()} for k in ['R440.2','C29.2','J1107.1','JP026.2','J1102.2']},
             pads_peak_uV=abs(z['R503.2']-z['R440.2'])*a['peak_A'],source=d['sha256'])
    return dict(states=coeff,cases=rows,scope='Two fixed incremental diode states. Each capacitor follows its own local common. Hold the two cathode drops fixed. Test separate return references. Exclude diode switching, lead and contact impedance, grid current and inductive coupling.')
if __name__=='__main__':
    assert __debug__
    dest=E/'capacitors.json'
    key=head()
    check='--check' in sys.argv
    measure=compare.read(dest)['mesh'] if check else solve()
    result=dict(**key,mesh=measure,estimate=analyze(measure))
    assert key==head()
    if check:assert result==compare.read(dest)
    else:dest.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print(measure['relative_to_C29_uohm'],result['estimate']['cases']['loss-drive-132-64.json'])
