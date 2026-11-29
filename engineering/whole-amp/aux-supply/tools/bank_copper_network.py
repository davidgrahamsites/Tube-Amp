"""Read actual board tracks and barrels. Solve the copper network at the bank interface."""
import argparse
from collections import defaultdict
import hashlib
import json
from math import pi
from pathlib import Path

import numpy as np
import pcbnew as k

MODULE=Path(__file__).resolve().parents[1]
BOARD=MODULE.parent/'three-board-layout/boards/Renegade_PowerControl.kicad_pcb'
BRANCHES=(('CTRL_AC1','JC008.1','D201.3','D203.2'),('CTRL_AC2','JC009.1','D202.3','D204.2'),
          ('BRIDGE_POS','JC014.1','D201.2','D202.2'),('BRIDGE_NEG','JC015.1','D203.3','D204.3'))
LOADS=(('CTRL_RAW','JC016.1','R801.1'),('NEG_RAW','JC017.1','U7.2'),('GND','JC018.1','U7.1'))


def contacts(board,ref):
    name,num=ref.split('.')
    return sorted({(p.GetPosition().x,p.GetPosition().y) for p in board.FindFootprintByReference(name).Pads()
                   if p.GetNumber()==num and p.IsOnLayer(k.F_Cu)})


def graph(board,net,foil,plating,temp):
    # Copper resistivity in ohm mm² per metre; all native coordinates are nm.
    rho=.01724*(1+.00393*(temp-20))
    edges=[]
    def node(pos,layer):
        return pos.x,pos.y,layer
    def barrel(pos,drill):
        radius=drill/2e6
        area=pi*((radius+plating/1000)**2-radius**2)
        edges.append((node(pos,k.F_Cu),node(pos,k.B_Cu),rho*board.GetDesignSettings().GetBoardThickness()/1e9/area))
    for t in board.GetTracks():
        if t.GetNetname()!=net:continue
        if isinstance(t,k.PCB_VIA):
            assert t.TopLayer()==k.F_Cu and t.BottomLayer()==k.B_Cu
            barrel(t.GetPosition(),t.GetDrillValue())
        else:
            resistance=rho*t.GetLength()/(t.GetWidth()*foil)
            edges.append((node(t.GetStart(),t.GetLayer()),node(t.GetEnd(),t.GetLayer()),resistance))
    for pad in board.GetPads():
        if pad.GetNetname()==net and pad.GetAttribute()==k.PAD_ATTRIB_PTH:
            drill=pad.GetDrillSize()
            assert drill.x==drill.y
            barrel(pad.GetPosition(),drill.x)
    return edges


def resistances(edges,ports):
    # Ground port 0 for each nodal solve. Keep only its connected island.
    adj=defaultdict(set)
    for a,b,r in edges:
        assert r>0 and a!=b
        adj[a].add(b);adj[b].add(a)
    seen={ports[0]};todo=[ports[0]]
    while todo:
        q=todo.pop()
        new=adj[q]-seen
        todo.extend(new);seen.update(new)
    assert set(ports)<=seen,(ports, set(ports)-seen)
    unknown=sorted(seen-{ports[0]})
    order={q:i for i,q in enumerate(unknown)}
    matrix=np.zeros((len(order),len(order)))
    for a,b,r in edges:
        if a not in seen:continue
        g=1/r
        for q in (a,b):
            if q in order:matrix[order[q],order[q]]+=g
        if a in order and b in order:
            matrix[order[a],order[b]]-=g
            matrix[order[b],order[a]]-=g
    currents=np.zeros((len(order),len(ports)-1))
    for i,q in enumerate(ports[1:]):currents[order[q],i]=1
    volts=np.linalg.solve(matrix,currents)
    assert np.max(np.abs(matrix@volts-currents))<1e-9
    z=volts[[order[q] for q in ports[1:]],:]
    assert np.max(np.abs(z-z.T))<1e-9
    return z


def extract(board,foil=70,plating=20,temp=100):
    groups={}
    for net,entry,*ends in (*BRANCHES,*LOADS):
        edges=graph(board,net,foil,plating,temp)
        trials=[]
        # Inject all current through one leg on the upper face. The other leg
        # remains electrically connected via actual PCB tracks and its barrel.
        for xy in contacts(board,entry):
            ports=[(*xy,k.F_Cu)]
            for ref in ends:
                coordinates=contacts(board,ref)
                assert len(coordinates)==1
                ports.append((*coordinates[0],k.F_Cu))
            z=resistances(edges,ports)
            row=dict(entry_xy_mm=[c/1e6 for c in xy],terminal_ohm=z.tolist())
            if len(ends)==2:
                shared=float(z[0,1])
                arms={ends[j]:float(z[j,j])-shared for j in range(2)}
                assert min(shared,*arms.values())>=-1e-9
                row.update(shared_ohm=shared,diode_ohm=arms)
            trials.append(row)
        groups[net]=dict(entry=entry,ends=ends,leg_trials=trials)
    return groups


def main(source=BOARD):
    evidence = BOARD.parents[1]/'review/bank-interface.json'
    expected = json.loads(evidence.read_bytes())['pcb_sha256']
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if digest != expected:
        raise ValueError('CB-142 requires the CB-139 single-anode board. Pass the earlier PCB with --board.')
    board=k.LoadBoard(str(source))
    rows=[dict(foil_um=foil,barrel_um=plating,copper_C=temp,nets=extract(board,foil,plating,temp))
          for foil,plating,temp in ((70,20,100),(55,15,100),(70,25,25))]
    result=dict(checkpoint='CB-142',pcb_sha256=digest,
                conditions='DC copper only. Centreline tracks, assumed barrel plating and finished-hole diameter. Each tab leg separately supplies the whole current. Other circuits on the same net do not take current in this copper measurement. No contact resistance, current crowding, etch taper, solder loss or inductance.',
                scenarios=rows)
    (MODULE/'results/bank-copper-network.json').write_text(json.dumps(result,indent=2)+'\n')
    for net,group in rows[0]['nets'].items():
        print(net,[[round(1000*v,3) for v in np.diag(t['terminal_ohm'])] for t in group['leg_trials']])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--board',type=Path,default=BOARD)
    main(parser.parse_args().board)
