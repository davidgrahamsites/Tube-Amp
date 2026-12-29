"""Extract small-signal impedances across the fitted equalizer passives."""
import numpy as np
from check_return_bridge_waveform import sp

TONES=(20,1000,20000)


def capture(deck,nodes):
    sp.load(deck)
    try:
        sp.cmd("op")
        values=[]
        for hz in TONES:
            sp.cmd(f"ac lin 1 {hz} {hz}")
            assert abs(sp.vector("frequency")[0]-hz)<1e-8
            values.append([complex(sp.vector("v("+n+")")[0]) for n in nodes])
        return np.array(values)
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")


def ports(deck,group_nodes):
    # Inject current from the minus node to the plus node. The resulting
    # matrix maps a branch current entering the circuit into the branch voltages.
    nodes=sorted(set(n for pair in group_nodes for n in pair)|{"signal"})
    ends=np.array([(nodes.index(a),nodes.index(b)) for a,b in group_nodes])
    zero=deck.replace("VINPUT pedal 0 DC 0 AC 1","VINPUT pedal 0 DC 0 AC 0")
    assert zero!=deck
    def project(values):
        return values[:,ends[:,0]]-values[:,ends[:,1]],values[:,nodes.index("signal")]
    ref,cmd=project(capture(deck,nodes))
    z=[];out=[]
    for a,b in group_nodes:
        measured,signal=project(capture(zero.replace(".end\n",f"I441 {b} {a} DC 0 AC 1\n.end\n"),nodes))
        z.append(measured);out.append(signal)
    return np.moveaxis(z,0,-1),np.array(out).T,ref,cmd


def changed_command(z,out,ref,cmd,nominal,values,is_cap,hz):
    # (I + Z ΔY)v = v0. A passive branch draws ΔY v additional current.
    dy=np.where(is_cap,2j*np.pi*hz*(values-nominal)*1e-12,1/values-1/nominal)
    matrix=np.eye(len(nominal))+z*dy[...,None,:]
    volts=np.linalg.solve(matrix,np.broadcast_to(ref,dy.shape)[...,None])[...,0]
    return cmd-np.sum(out*dy*volts,axis=-1)
