"""Keep separate terminal signatures. Reduce only the nominal parallel pair for four heat inputs."""
from itertools import combinations_with_replacement
import numpy as np
from vent_sources import SMALL,E,read
from ports import response

PHYSICAL = {
    "B_PRE":"J1007.2 R21.1 J1003.4 R29.1 R30.1 R146.1",
    "DR_CF":"J1003.6 R22.1 R145.1 C140.1 R140.1",
    "DR_FEED":"C141.2 R23.1 R144.1 C15.1",
    "DR_HALF":"C140.2 C141.1 R141.2 R142.1",
    "DR_K2":"J1002.6 C10.1 R16.1",
    "DR_K3":"J1003.3 C14.1 R20.1",
    "DR_P3":"J1003.1 R21.2 R146.2"
}


def validate(group,table):
    vector = np.asarray(group["terminal_ohm"])
    elements = group["elements"]
    assert np.isfinite(table).all() and np.isfinite(vector).all()
    assert table.shape==(group["rows"],4+len(elements))
    assert group["residual"]<1.e-6 and group["reciprocity_ohm"]<1.e-7
    expected = [vector[i,j] if i==j else vector[i,j]+vector[j,i] for i,j in elements]
    error = float(np.max(np.abs(table[:,4:].sum(axis=0)-expected)))
    assert error<max(1.e-9,.00003*vector.max())
    return error


def physical(board):
    assert tuple(PHYSICAL)==SMALL
    results,bases = {},{}
    for net,text in PHYSICAL.items():
        labels = text.split()
        assert set(labels)=={p.id for p in board.pads() if p.net==net}
        h = .1 if net=="B_PRE" else .075
        print("vent_ports.py",net,"terminals",len(labels),"step",h,flush=True)
        group,table = response(board,net,labels,h)
        validate(group,table)
        results[net],bases[net] = group,table
    return results,bases


def nominal(group,table):
    reference = read(E/"main-ports.json")["groups"]["B_PRE"]
    assert group["anchor"]==reference["anchor"]=="J1007.2"
    assert group["sinks"]==reference["sinks"]+["R146.1"]
    assert group["sinks"][0]=="R21.1"
    # y = T x. The heat reader supplies the complete R21 current in x[0].
    # Two equal 200 kilohm resistors split it into pins R21.1 and R146.1.
    t = np.zeros((5,4))
    t[:4,:] = np.eye(4)
    t[0,0] = t[4,0] = .5
    logical = np.array([0,1,2,3,0])
    index = list(combinations_with_replacement(range(4),2))
    conversion = np.zeros((len(group["elements"]),len(index)))
    for col,(i,j) in enumerate(group["elements"]):
        p,q = logical[i],logical[j]
        conversion[col,index.index(tuple(sorted((p,q))))] = t[i,p]*t[j,q]
    matrix = t.T@np.asarray(group["terminal_ohm"])@t
    tiles = np.column_stack((table[:,:4],table[:,4:]@conversion))
    rec = dict(group,sinks=reference["sinks"],elements=index,terminal_ohm=matrix.tolist(),
        reciprocity_ohm=float(np.max(abs(matrix-matrix.T))),mapping=t.tolist(),
        physical_sinks=group["sinks"],sink_1_mode="Aggregate R21 and R146. Equal nominal branch currents.")
    rec["conservation_ohm"] = validate(rec,tiles)
    # Exercise all sink axes and each signed sum. This determines the full quadratic form.
    cases = list(np.eye(4))
    for i,j in index:
        if i!=j:
            cases.extend((np.eye(4)[i]+np.eye(4)[j],np.eye(4)[i]-np.eye(4)[j]))
    worst = 0.
    for x in cases:
        y = t@x
        before = table[:,4:]@np.array([y[i]*y[j] for i,j in group["elements"]])
        after = tiles[:,4:]@np.array([x[i]*x[j] for i,j in index])
        worst = max(worst,float(np.max(abs(after-before))))
        assert np.min(after)>-1.e-12
    assert worst<1.e-12
    return rec,tiles,dict(signed_tests=len(cases),max_tile_difference_W=worst,transform=t.tolist(),
        label_order=reference["sinks"],physical_order=group["sinks"])

