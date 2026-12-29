"""Resolve DC port coupling on the actual multi-drop nets. Retain tile responses for each pair."""
from pathlib import Path
from itertools import combinations_with_replacement
from types import SimpleNamespace
import sys
import numpy as np
from loopviz.solver.network import build_network,TerminalSpec
from loopviz.solver.dc import solve_network
from adapter import E,settings,actual,finish,version,sha,pcb,dump,read
from dissipation import loss
from foil import tiles,TILE


# A plus sign joins physical pins of one device at the component. All other poles remain separate.
CIRCUITS={
 'main':{
    '+12V':'J1005.1 K1.1 K2.1',
    'COIL_CH':'J1005.2 K1.16 K2.16',
    '+15V':'JM903.1 U900.8 U901.7',
    '-15V':'JM903.3 U900.4 U901.4',
    'BIAS_OUT':'J1006.1 R33.2 R34.2',
    'B_EARLY':'J1007.1 R4.1 R7.1 R12.1 R15.1',
    'B_PRE':'J1007.2 R21.1 J1003.4 R29.1 R30.1'},
 'power':{
    'B_RECT':'J1106.1 D4.1 D6.1',
    'B_RAW':'J1106.3 C29.1 C30.1 R501.1 R546.1',
    'B_SCREEN':'J1106.5 C26.1 J1110.1 J1111.1',
    'B_PRE':'J1110.2 J1105.2 R17.1 C25.1 C13.1 R520.1 R532.1',
    'B_EARLY':'R17.2 J1105.1 C12.1',
    'BIAS_FILTER':'R39.2 C27.2 R38.1',
    'BIAS_RAW':'D7.2 C28.2 R39.1',
    'BIAS_ADJ':'R38.2 RV10.1 D440.1',
    'BIAS_OUT':'D440.2 J1104.3 R440.1 R441.1',
    'PRE_HEAT_A':'J1108.1 R508.1 R512.1',
    'PRE_HEAT_B':'J1108.2 R509.1 R513.1',
    'HREF':'R510.2 R511.2 R514.2 R515.2',
    'CTRL_RAW':'JC021.1 JC032.1 U6.5+U6.6',
    'U4_SAFE':'JC033.1 R801.1 R242.1',
    '+12V':'U4.3 J1101.1 U210.8+U210.9 JC034.2 U211.6',
    'U5_FILTERED_IN':'R804.2 U5.1 J1112.1',
    'BRK_OUT':'U210.23+U210.24 R803.1',
    '+5V':'L201.2 U1.14 U2.14 U3.4 U301.5 U302.5 R215.1'},
 'reverb':{
    '+12V':'JR6.4 K3.1',
    '+15V':'JR6.1 U10.8 U11.8 U12.8 U630.11 U631.7',
    '-15V':'JR6.3 U10.4 U11.4 U12.4 U630.6 U631.4',
    'DRIVE_REF':'JR2.2 C610.2 C611.1 NT630.1',
    'DRIVER':'U10.7 R604.1 R605.1'}}


def quadrature(g,flow):
    q=loss(g,SimpleNamespace(link_current=flow))
    a,b=tiles(g,q)
    rows={(0,i,x,y):p for i,x,y,p in a}
    for i,x,y,p in b:
        key=(1,i,x,y)
        rows[key]=rows.get(key,0.)+p
    assert abs(sum(rows.values())-sum(q))<max(1.e-10,1.e-7*sum(q))
    return rows


def response(board,net,labels,h):
    ports=[]
    for label in labels:
        pads=[p for pin in label.split('+') for p in board.find_pads(*pin.split('.'))]
        assert pads and {p.net for p in pads}=={net},(net,label,[p.net for p in pads])
        ports.append(TerminalSpec(label,pads))
    graph=build_network(board,{net},ports,settings(1.,h,15))
    assert not graph.warnings,(net,graph.warnings)
    keys=[graph.terminals[k] for k in labels]
    assert len(keys)==len(set(keys)),(net,labels,keys)
    source=keys[0]
    currents=[]
    trans=[]
    err=[]
    for k in keys[1:]:
        r,groups=solve_network(graph,{source:1.,k:-1.},source,direct_max=185000)
        assert len({groups[v] for v in keys})==1
        err.append(r.stats.residual)
        trans.append([r.v[source]-r.v[j] for j in keys[1:]])
        currents.append(r.link_current.copy())
    a=np.array(trans)
    reciprocity=float(np.max(abs(a-a.T)))
    assert reciprocity<1.e-7 and max(err)<1.e-6,(net,err,reciprocity)
    idx=list(combinations_with_replacement(range(len(currents)),2))
    # Extract each cross term from a sum. Keep signed correlations for opposed returns.
    diag=[quadrature(graph,x) for x in currents]
    cells={}
    def enter(col,values,factor):
        for key,p in values.items():
            if key not in cells:cells[key]=np.zeros(len(idx))
            cells[key][col]+=factor*p
    for col,(i,j) in enumerate(idx):
        if i==j:enter(col,diag[i],1.)
        else:
            enter(col,quadrature(graph,currents[i]+currents[j]),1.)
            enter(col,diag[i],-1.)
            enter(col,diag[j],-1.)
    table=np.asarray([list(k)+v.tolist() for k,v in cells.items()])
    compare=table[:,4:].sum(axis=0)-[a[i,j] if i==j else a[i,j]+a[j,i] for i,j in idx]
    peak=float(np.max(abs(compare)))
    assert peak<max(1.e-9,.00003*a.max()),(net,peak)
    return dict(net=net,grid_mm=h,anchor=labels[0],sinks=labels[1:],residual=max(err),nodes=graph.n_nodes,
             reciprocity_ohm=reciprocity,conservation_ohm=peak,elements=idx,
             terminal_ohm=a.tolist(),rows=len(table)),table


def run(tag):
    board=finish(actual(tag))
    p=pcb(tag)
    prior=read(E/(tag+'-branches.json'))
    assert prior['pcb_hash']==sha(p)
    file=Path(__file__)
    out=dict(tag=tag,pcb_hash=sha(p),tile_mm=TILE,revision=version(),reader_hash=sha(file),
        code_hash={k:sha(file.with_name(k+'.py')) for k in ('adapter','foil','dissipation')},
        groups={},hardware_verified=False,release=False)
    tables={}
    for name,pins in CIRCUITS[tag].items():
        h=prior['groups'].get(name,{}).get('cell_mm',.075)
        print('ports.py',tag,name,h,flush=True)
        g,table=response(board,name,pins.split(),h)
        out['groups'][name]=g
        tables[name]=table
        print('matrix',g['nodes'],g['rows'],g['conservation_ohm'],flush=True)
    assert sha(p)==out['pcb_hash'] and sha(file)==out['reader_hash']
    path=E/(tag+'-ports.npz')
    np.savez_compressed(path,**tables)
    out['basis_file_hash']=sha(path)
    dump(E/(tag+'-ports.json'),out)


if __name__=='__main__':run(sys.argv[1])
