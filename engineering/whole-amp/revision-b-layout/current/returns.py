"""Transfer from tank drive current to the two recovery references at DC."""
from loopviz.solver.network import build_network,TerminalSpec
from loopviz.solver.dc import solve_network
from adapter import E,settings,actual,pcb,finish,version,sha,dump
from tie import strip,join
from pathlib import Path

AMP=.014869
SOURCE='JR2.2'
REF='JR3.2'
REC=['R606.2','R607.2']
ENDS=['C610.2','C611.1','JR6.2']


def sample(network,end,shunt):
    a=network.terminals
    links=[(a[SOURCE],a[REF],1/shunt)] if shunt else []
    sol,groups=solve_network(network,{a[SOURCE]:AMP,a[end]:-AMP},a[end],extra=links,direct_max=160000)
    assert len({groups[v] for v in a.values()})==1 and sol.stats.residual<1.e-6
    v={k:float(sol.v[w]) for k,w in a.items()}
    # Use V(JR3.2)-V(R606.2) for H6 because the corresponding source in tank.py has a minus sign.
    shift={pin:1.e3*(v[REF]-v[pin])/AMP for pin in REC}
    current=(v[SOURCE]-v[REF])/shunt if shunt else 0.
    return dict(end=end,extra_between_jacks_mohm=1000*shunt if shunt else None,
           extra_mA=current*1.e3,driven_mohm=1.e3*(v[SOURCE]-v[end])/AMP,
           recovery_mohm=shift,peak_uV=max(abs(t) for t in shift.values())*AMP*1.e3,
           below_1mohm=all(abs(t)<1 for t in shift.values()),residual=sol.stats.residual)


def group(b,h,wall,barrel=False):
    terminals=[]
    for p in [SOURCE]+([] if barrel else [REF])+REC+ENDS:
        pads=b.find_pads(*p.split('.'))
        assert len(pads)==1 and pads[0].net=='GND'
        terminals.append(TerminalSpec(p,pads))
    g=build_network(b,{'GND'},terminals,settings(AMP,h,wall))
    if barrel:
        # Leave the actual pickup hole in the circuit. Contact it at the solder side only.
        via,=[v for v in g.vias if v.label==REF]
        layers=dict(via.layer_nodes)
        assert 'F.Cu' in layers and 'B.Cu' in layers and len(via.barrel_links)==3
        g.terminals[REF]=layers['B.Cu']
    print('returns.py',h,wall,g.n_nodes,g.warnings,flush=True)
    rows=[]
    for end in (['JR6.2'] if barrel else ENDS):
        for shunt in ([None,.050,.010] if barrel else [None,.050]):
            row=sample(g,end,shunt)
            rows.append(row)
            print(end,shunt,row['recovery_mohm'],row['peak_uV'],flush=True)
    return dict(pickup_contact='back pad only' if barrel else 'whole pad',wall_um=wall,cell_mm=h,nodes=g.n_nodes,warnings=g.warnings,rows=rows)


def main():
    rev=version()
    b=actual('reverb')
    path=pcb('reverb')
    original=sha(path)
    steel=strip(b)
    data=dict(revision=rev,pcb_hash=original,amp_A_peak=AMP,strip_area_mm2=steel.geom.area,
       tied_nets=['DRIVE_REF','GND','PICKUP_REF'],source=SOURCE,reference=REF,receivers=REC,
       module_hash={n:sha(Path(__file__).with_name(n)) for n in ('adapter.py','returns.py','tie.py')},
       cases={},release=False,hardware_verified=False)
    for name,board,wall,step in [('nominal',b,20,.10),('reduced',finish(b),15,.10),('fine',finish(b),15,.075)]:
        data['cases'][name]=group(join(board,steel),step,wall)
    data['cases']['fine_barrel']=group(join(finish(b),steel),.075,15,True)
    assert original==sha(path)
    dump(E/'reverb-transfer.json',data)


if __name__=='__main__':main()
