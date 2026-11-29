"""Solve native copper as a two-layer conducting sheet with finite plated-hole resistance."""
import argparse
import json
from itertools import product
from math import pi
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import splu
from shapely import intersects_xy
from shapely.geometry import LineString, Point, Polygon

PORTS = {
    'CTRL_AC1': ('JC008.1', 'D201.3', 'D203.2'),
    'CTRL_AC2': ('JC009.1', 'D202.3', 'D204.2'),
    'BRIDGE_POS': ('JC014.1', 'D201.2', 'D202.2'),
    'BRIDGE_NEG': ('JC015.1', 'D203.3', 'D204.3'),
    'CTRL_RAW': ('JC016.1', 'R801.1'), 'NEG_RAW': ('JC017.1', 'U7.2'), 'GND': ('JC018.1', 'U7.1'),
}
REPACKED_ENTRY = {'CTRL_AC1':'JC021.4', 'CTRL_AC2':'JC021.2', 'BRIDGE_POS':'JC021.3',
                  'BRIDGE_NEG':'JC021.5', 'CTRL_RAW':'JC021.1', 'NEG_RAW':'JC022.2', 'GND':'JC022.1'}
LAYERS = ('F.Cu', 'B.Cu')


def disk(xy, r):
    return Point(xy).buffer(r, quad_segs=24)


def network(net, ports, h, rho, foil, plating, board_thickness):
    pieces = {layer: [] for layer in LAYERS}
    terminals = {}
    for land in sorted(net['lands'], key=lambda item: item['xy']):
        poly = Polygon(land['outline'])
        pieces[land['layer']].append(poly)
        if land['layer'] == 'F.Cu' and land['ref'] in ports:
            terminals.setdefault(land['ref'], []).append(poly)
    for trace in net['traces']:
        poly = LineString([trace['start'], trace['end']]).buffer(trace['width_mm']/2, quad_segs=16)
        pieces[trace['layer']].append(poly)
    for hole in net['holes']:
        if 'via_diameter_mm' in hole:
            for layer in LAYERS:
                pieces[layer].append(disk(hole['xy'], hole['via_diameter_mm']/2))
    bounds = np.array([p.bounds for faces in pieces.values() for p in faces])
    xmin, ymin = np.floor(bounds[:, :2].min(axis=0)/h)*h
    xmax, ymax = bounds[:, 2:].max(axis=0)
    x = np.arange(xmin+h/2, xmax+h, h)
    y = np.arange(ymin+h/2, ymax+h, h)

    def cells(poly):
        left, bottom, right, top = poly.bounds
        xx = np.flatnonzero((x>=left) & (x<=right))
        yy = np.flatnonzero((y>=bottom) & (y<=top))
        j, i = np.nonzero(intersects_xy(poly, x[xx][None,:], y[yy][:,None]))
        return yy[j], xx[i]

    metal = np.zeros((2, len(y), len(x)), dtype=bool)
    for k, layer in enumerate(LAYERS):
        for poly in pieces[layer]:
            j, i = cells(poly)
            metal[k,j,i] = True
    for hole in net['holes']:
        j, i = cells(disk(hole['xy'], hole['drill_mm']/2))
        metal[:,j,i] = False
    ids = np.full(metal.shape, -1, dtype=int)
    ids[metal] = np.arange(metal.sum())
    electrodes = {}
    for ref, lands in terminals.items():
        electrodes[ref] = []
        for land in lands:
            j, i = cells(land)
            selected = metal[0,j,i]
            j, i = j[selected], i[selected]
            assert len(j)>0, ref
            port = ids[0,j[0],i[0]]
            ids[0,j,i] = port
            electrodes[ref].append(port)
    src, dst, values = [], [], []
    sheet_siemens = (foil/1000)/(rho/1000)  # foil mm divided by ohm mm
    def add(a,b,g):
        keep = (a>=0)&(b>=0)&(a!=b)
        src.extend(a[keep]); dst.extend(b[keep]); values.extend([g]*int(keep.sum()))
    add(ids[:,1:,:], ids[:,:-1,:], sheet_siemens)
    add(ids[:,:,1:], ids[:,:,:-1], sheet_siemens)
    for hole in net['holes']:
        radius = hole['drill_mm']/2
        j,i = cells(disk(hole['xy'], radius+h))
        keep = metal[0,j,i] & metal[1,j,i]
        j,i = j[keep],i[keep]
        assert len(j)>0
        area = pi*((radius+plating/1000)**2-radius**2)
        g = area / (rho/1000 * board_thickness)
        add(ids[0,j,i],ids[1,j,i],g/len(j))
    count = int(metal.sum())
    a=np.array(src); b=np.array(dst); conductance=np.array(values)
    lap = sparse.coo_matrix((np.r_[conductance,conductance,-conductance,-conductance],
                             (np.r_[a,b,a,b],np.r_[a,b,b,a])), shape=(count,count)).tocsr()
    refs = [(ref, i) for ref, parts in electrodes.items() for i in range(len(parts))]
    nodes = [electrodes[ref][idx] for ref,idx in refs]
    _, islands = connected_components(lap, directed=False)
    assert len(set(islands[nodes])) == 1, (refs, islands[nodes])
    rest = np.flatnonzero((islands==islands[nodes[0]]) & (np.arange(count)!=nodes[0]))
    sub = lap[rest,:][:,rest].tocsc()
    located = np.searchsorted(rest, nodes[1:])
    currents = np.zeros((len(rest), len(located)))
    currents[located, np.arange(len(located))] = 1
    volts = splu(sub).solve(currents)
    assert np.max(np.abs(sub@volts-currents)) < 1e-7
    z = volts[located]
    assert np.max(np.abs(z-z.T)) < 1e-9
    return refs, z, len(rest)+1


def port_matrix(refs, z, groups):
    # Recover the floating port admittance, then join selected metal contacts.
    small = np.linalg.inv(z)
    g = np.zeros((len(refs),len(refs)))
    g[1:,1:]=small
    g[0,1:]=-small.sum(axis=0); g[1:,0]=-small.sum(axis=1)
    g[0,0] = small.sum()
    joined = [list(group) for group in groups]
    for idx in range(len(refs)):
        if all(idx not in group for group in joined):
            joined.append([idx])
    membership = np.zeros((len(refs),len(joined)))
    for j,group in enumerate(joined):
        membership[group,j] = 1
    reduced = membership.T @ g @ membership
    inv = np.linalg.inv(reduced[1:,1:])
    return inv[:len(groups)-1,:len(groups)-1]


def solve(data, h, foil, plating, temp):
    rho=.01724*(1+.00393*(temp-20))
    nets={}
    for name,(entry,*ends) in PORTS.items():
        actual = {land['ref'] for land in data['nets'][name]['lands']}
        if entry not in actual:
            entry = REPACKED_ENTRY[name]
            assert entry in actual, (name, entry)
        extra=[p.split('.')[0]+'.1' for p in ends if p.endswith('.3') and p.startswith('D')]
        refs,z,count=network(data['nets'][name], [entry,*ends,*extra],h,rho,foil,plating,data['board_thickness_mm'])
        def find(label):
            return [idx for idx, (ref,_) in enumerate(refs) if ref==label]
        source=find(entry)
        assert source and all(find(pin) for pin in ends+extra)
        terms={}
        anodes = [pin for pin in ends if pin.startswith('D') and pin.endswith('.3')]
        for choices in product(('both', '1', '3'), repeat=len(anodes)):
            selected = dict(zip(anodes, choices))
            paths=[]
            for pin in ends:
                if pin.startswith('D') and pin.endswith('.3'):
                    pair=[pin.split('.')[0]+'.1',pin]
                    lead=selected[pin]
                    pins=pair if lead=='both' else [pair[0 if lead=='1' else 1]]
                else:
                    pins=[pin]
                paths.append([i for label in pins for i in find(label)])
            trials=[]
            injections = [source] + [[n] for n in source] if len(source)>1 else [source]
            for leg in injections:
                zz=port_matrix(refs,z,[leg,*paths])
                trial=dict(input_legs=len(leg),terminal_ohm=zz.tolist())
                if len(ends)==2:
                    shared=float(zz[0,1])
                    trial.update(shared_ohm=shared,diode_ohm={p:float(zz[j,j])-shared for j,p in enumerate(ends)})
                trials.append(trial)
            case_name = ','.join(choices) or 'single'
            terms[case_name]=dict(ends=ends,leg_trials=trials)
        nets[name]=dict(entry=entry,sheet_nodes=count,lead_cases=terms)
    assert set(nets)==set(PORTS)
    return dict(grid_mm=h,foil_um=foil,plating_um=plating,copper_C=temp,nets=nets)


def check_uniform_strip():
    def land(ref, x0, x1):
        return dict(ref=ref, layer='F.Cu', xy=[x0,0], outline=[[x0,0],[x1,0],[x1,1],[x0,1]])
    strip = dict(lands=[land('foil',0,10),land('left',0,.099),land('right',9.901,10)], traces=[],holes=[])
    _, z, _ = network(strip, ['left','right'], .1, .01724, 70, 20, 1.6)
    expected = .01724/1000 * 9.9/.07
    assert abs(z[0,0]/expected-1)<1e-9


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('geometry',type=Path);parser.add_argument('output',type=Path)
    parser.add_argument('--grid',type=float,default=.15); parser.add_argument('--foil',type=float,default=70)
    parser.add_argument('--plating',type=float,default=20);parser.add_argument('--copper-temp',type=float,default=100)
    args=parser.parse_args()
    check_uniform_strip()
    data=json.loads(args.geometry.read_text())
    result=solve(data,args.grid,args.foil,args.plating,args.copper_temp)
    result.update(checkpoint='CB-144',pcb_sha256=data['pcb_sha256'],
                  scope='Uniform square sheet mesh with finite plated barrels. Pad surface is equipotential at a named terminal. One-anode and joined-anode sensitivity; no internal bond wire, spreading into solder, inductance, or contact heating.')
    args.output.write_text(json.dumps(result,indent=2)+'\n')
