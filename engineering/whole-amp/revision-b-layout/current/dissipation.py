"""Translate LoopViz branch current into copper loss. Keep barrel and sheet watts distinct."""
import numpy as np
from loopviz.solver.network import BARREL,FACE_X,FACE_Y
from loopviz.solver.fields import layer_fields


def loss(nw,sol):
    result=np.zeros(len(nw.g))
    cu=np.isin(nw.kind,[FACE_X,FACE_Y,BARREL])
    assert np.all(nw.g[cu]>0)
    result[cu]=sol.link_current[cu]**2/nw.g[cu]
    assert np.isfinite(result).all()
    return result


def summarize(res):
    net=res.network
    watts=loss(net,res.solution)
    current=res.settings.current_a
    predicted=res.total_copper_r_mohm*.001*current**2
    assert abs(watts.sum()-predicted)<max(1.e-10,predicted*1.e-5)
    parts={s.net:s.r_mohm for s in res.segments if s.net}
    assert abs(sum(parts.values())-res.total_copper_r_mohm)<1.e-8
    parts_mW={n:v*current**2 for n,v in parts.items()}
    via_mW=float(watts[net.kind==BARREL].sum()*1.e3)
    barrels=[dict(label=v.label,kind=v.kind,x=v.x,y=v.y,net=v.net,mW=float(1e3*watts[v.barrel_links].sum()))
             for v in net.vias if v.barrel_links and watts[v.barrel_links].sum()>1e-12]
    assert abs(sum(z['mW'] for z in barrels)-via_mW)<1e-7
    return dict(barrels=barrels,current_A=current,h_mm=net.grid.h,plating_um=res.settings.plating_um,
        resistance_mohm=res.total_copper_r_mohm,voltage_mV=res.total_copper_r_mohm*current,
        dissipation_mW=predicted*1.e3,barrel_mW=via_mW,foil_mW=predicted*1.e3-via_mW,
        integrated_mW=float(watts.sum()*1e3),residual=res.solution.stats.residual,
        leg_mohm=parts,leg_mW=parts_mW,warnings=res.warnings,
        vias=[dict(name=v.label,current_A=v.current_a,fraction=v.share)for v in res.vias if v.kind=='via'])


def fields(res):
    """Split link dissipation between adjacent cells. Never infer heating from a smoothed color."""
    nw,sol=res.network,res.solution
    watts=loss(nw,sol)
    expected=float(watts[nw.kind!=BARREL].sum())
    integrated=0
    for lay,field in zip(nw.layers,layer_fields(nw,sol),strict=True):
        cell=np.zeros_like(field.j,dtype=float)
        hx=np.where(lay.link_x>=0,watts[np.maximum(lay.link_x,0)],0.)*.5
        hy=np.where(lay.link_y>=0,watts[np.maximum(lay.link_y,0)],0.)*.5
        cell[:,:-1]+=hx
        cell[:,1:]+=hx
        cell[:-1,:]+=hy
        cell[1:,:]+=hy
        integrated+=cell.sum()
        yield field,cell*1.e3/nw.grid.h**2
    assert abs(integrated-expected)<1.e-10
