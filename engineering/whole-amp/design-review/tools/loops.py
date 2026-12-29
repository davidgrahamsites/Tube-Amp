"""Check selected real copper paths. Use only the exported passive connection graph."""
from collections import defaultdict
from heapq import heappush,heappop
from hashlib import sha256
from itertools import count
from pathlib import Path
import json
import sys
import numpy as np

from native_checks import OUT,PCB,WHOLE


ROUTES={
 'Main':'''JM035.1 R1.1
R1.2 K1.4
K1.6 JM008.1 R2.1
K1.8 JM023.1 R10.1
R2.2 JM032.1
R10.2 JM032.1
JM037.1 R31.1
K2.4 JM902.1
K2.13 JM902.3
JM902.5 R908.1
R908.2 U901.3
JM902.4 R100.2
JM902.4 R909.1
U901.7 C903.1
U901.4 C904.1
C903.2 C904.2
R909.2 U901.2
R911.2 U901.6
JM001.1 K1.1
K1.16 JM014.1
JM001.1 K2.1
K2.16 JM014.1''',
 'PowerControl':'''JC021.4 D201.1
JC021.4 D203.2
JC021.2 D202.1
JC021.2 D204.2
D201.2 JC021.3
D202.2 JC021.3
D203.3 JC021.5
D204.3 JC021.5
JC021.1 C209.1
C209.2 JC022.1
C212.1 JC022.1
C212.2 JC022.2
JC007.1 Q2.3
Q2.3 D342.2
D342.1 JC001.1
Q2.2 JC022.1
Q2.2 R342.2
U3.2 JC022.1
JP011.1 D3.2
D3.1 D4.2
D4.1 JP006.1
JP012.1 D5.2
D5.1 D6.2
D6.1 JP006.1
JP005.1 C29.1
C29.2 C30.1
C30.2 JP008.1''',
 'Reverb':'''JR6.4 K3.1
JR6.5 K3.16
K3.1 D341.1
K3.16 D341.2
U10.7 R605.1
R605.2 C603.1
C603.2 JR2.1
JR2.2 C610.2
JR2.2 C611.1
JR2.2 JR6.2
JR2.2 C616.2
JR2.2 C617.1
JR3.1 C604.1
C604.2 U11.3
JR3.2 R606.2
JR3.2 R607.2
JR3.2 JR6.2
U10.8 C610.1
U10.4 C611.2
C610.2 C611.1
U11.8 C612.1
U11.4 C613.2
C612.2 C613.1
U12.8 C614.1
U12.4 C615.2
C614.2 C615.1
JR1.1 R612.1
JR1.2 JR5.2
K3.6 JR3.2
K3.11 JR5.2
JR5.1 R612.2'''}

# Each source pair is a hypothetical unit-current injection on ONE board.
# Separate it from the signal reference port. No DC conduction through the tank is assumed.
PORTS={
 'Reverb':['JR2.2 C616.2 JR3.2 R607.2','JR2.2 C617.1 JR3.2 R607.2',
           'JR2.2 C610.2 JR3.2 R606.2','JR2.2 C611.1 JR3.2 R606.2',
           'JR2.2 JR6.2 JR3.2 R606.2','JR2.2 JR6.2 JR3.2 R607.2',
           'JR2.2 C610.2 JR3.2 R607.2','JR2.2 C611.1 JR3.2 R607.2',
           'K3.6 JR6.2 JR3.2 R606.2','K3.11 JR5.2 JR3.2 R607.2',
           'JR1.2 JR5.2 JR3.2 R607.2','JR6.2 C610.2 JR3.2 R607.2'],
 'Main':['C903.2 C904.2 JM902.4 R909.1','JM901.2 JM036.2 JM902.4 R909.1',
         'JM903.2 C903.2 JM902.4 R909.1','JM902.2 JM902.4 R2.2 JM032.1'],
 'PowerControl':['Q2.2 JC022.1 U3.2 JC022.1','Q2.2 JC022.1 C212.1 JC022.1',
                 'C209.2 JC022.1 C212.1 JC022.1','C209.2 JC022.1 U3.2 JC022.1',
                 'C30.2 JP008.1 C25.2 JP008.1']}


def pin(id):
    return ('pin',*id.split('.'))


def network(board):
    links=defaultdict(list)
    for a,b,mm,r in board['dc_model']['edges']:
        if a==b:
            continue
        assert r>0
        links[tuple(a)].append((tuple(b),mm,r))
        links[tuple(b)].append((tuple(a),mm,r))
    return links


def path(adj,start,end):
    source,target=pin(start),pin(end)
    seq=count()
    heap=[(0,next(seq),source,[])]
    seen=set()
    while heap:
        length,_,n,prev=heappop(heap)
        if n in seen:
            continue
        seen.add(n)
        if n==target:
            return length,prev+[n]
        for m,d,_ in adj[n]:
            if m not in seen:
                heappush(heap,(length+d,next(seq),m,prev+[n]))
    return None,[]


def unit(adj,source,reference):
    # Kirchhoff current law on the connected passive component. Unit amperes are
    # normalization only. A real path also includes the rest of its loop.
    nodes={reference}
    stack=[reference]
    while stack:
        v=stack.pop()
        for u,_,_ in adj[v]:
            if u not in nodes:
                nodes.add(u)
                stack.append(u)
    if source not in nodes:
        return None
    idx={k:i for i,k in enumerate(sorted(nodes-{reference},key=str))}
    mat=np.zeros((len(idx),len(idx)))
    for v,i in idx.items():
        for u,_,r in adj[v]:
            mat[i,i]+=1/r
            if u in idx:
                mat[i,idx[u]]-=1/r
    rhs=np.zeros(len(idx))
    rhs[idx[source]]=1
    y=np.linalg.solve(mat,rhs)
    assert max(abs(mat@y-rhs))<1e-7
    return {reference:0.,**{k:float(y[i]) for k,i in idx.items()}}


def transfer(adj,pins):
    a,b,c,d=map(pin,pins.split())
    u=unit(adj,a,b)
    if u is None or c not in u or d not in u:
        return dict(ports=pins,connected=False)
    v=unit(adj,c,d)
    z=u[c]-u[d]
    reverse=v[a]-v[b]
    assert abs(z-reverse)<1e-9
    return dict(ports=pins,connected=True,source_mohm=1000*u[a],transfer_mohm=z*1000,
                reverse_mohm=reverse*1000,reciprocity_error_ohm=abs(z-reverse))


def check(geometry):
    report=dict(scope='Frozen drafts. Centre-line lengths include vias. Resistance uses joined_copper, 35 µm foil, 20 µm via walls, 20 °C, 1 µΩ pad ties and one board at a time. No external wiring, current magnitude, inductance, capacitance, frequency response or release clearance inferred.',
                boards={},hardware_verified=False)
    data=json.loads(geometry.read_text())
    for name,board in data.items():
        digest=sha256((PCB/('Renegade_'+name+'.kicad_pcb')).read_bytes()).hexdigest()
        assert digest==board['board_sha256']
        adj=network(board)
        routes={}
        for line in ROUTES[name].splitlines():
            stops=line.split()
            for a,b in zip(stops,stops[1:]):
                length,_=path(adj,a,b)
                routes[a+' '+b]=None if length is None else round(length,3)
        ports=[transfer(adj,p) for p in PORTS[name]]
        report['boards'][name]=dict(sha256=digest,thickness_mm=board['dc_model']['thickness_mm'],
                routes_mm=routes,transfers=ports)
        print(name,routes)
        print([round(p['transfer_mohm'],5) if p['connected'] else None for p in ports])
    harness=json.loads((WHOLE/'three-board-layout/panel-jack-harness.json').read_text())
    for ref,pins in [('JM902',{str(r['pin']):r['net'] for r in harness['pinout']}),
                     ('JM903',{str(i):n for i,n in enumerate(harness['receiver_supply']['pins'],1)})]:
        actual={p['n']:p['net'] for p in data['Main']['features'][ref]['pads']}
        assert actual==pins
        report[ref]=actual
    (OUT/'loops.json').write_text(json.dumps(report,indent=2,allow_nan=False,ensure_ascii=False)+'\n')


if __name__=='__main__':
    check(Path(sys.argv[1]))
