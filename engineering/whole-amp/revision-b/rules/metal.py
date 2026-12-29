"""Conductor comparison for design inputs. No copper is placed or sized for production."""
from math import pi,ceil

# Two conservative first-pass screens. The small-current rows are round
# planning allowances above the older Fig. 3 internal curve. They are not
# an IPC-2152 calculation. Use measured IPC-2152 data for a separate comparison.
AREA_MIL2 = [(.10,4),(.25,12),(.5,24),(1,55),(1.5,90),(2,125),(3,230),(4,340),(5,450)]
TEMP=80
RHO=0.01724 # ohm mm^2 / m at 20 C
ALPHA=.00393


def rho(t=TEMP):
    return RHO*(1+ALPHA*(t-20))


def track_mohm(length_mm,width_mm,um,t=TEMP,narrow=.2):
    return rho(t)*length_mm*1000/(width_mm*(1-narrow)*um)


def via_mohm(plate_um=20,diameter_mm=.30,length_mm=1.76,t=TEMP):
    # Use only the circumference at the specified minimum finished bore.
    return rho(t)*length_mm*1000/(pi*diameter_mm*plate_um)


def target(i,budget_mohm,length_mm,um,old_mm=.3,barrels=0,plating=20,t=TEMP):
    assert i>0 and length_mm>0 and um>0 and 0<=barrels==int(barrels)
    v=barrels*via_mohm(plating,t=t)
    remaining=budget_mohm-v
    if remaining<=0:
        return dict(fit=False,reason='Via loss alone uses the branch allowance.',via_mohm=v)
    # mm × ohm mm²/m ÷ 1,000 = ohm mm²
    w=rho(t)*length_mm*1000/um/remaining
    mil=next((area for amps,area in AREA_MIL2 if i<=amps),None)
    if mil is None:
        return dict(fit=False,reason='Beyond the planning table.')
    a=mil*.0254**2
    w2=a*1000/um
    floor=max(w2,w)
    preferred=max(old_mm,ceil(100*floor*2/.8)/100)
    minimum=max(old_mm,ceil(100*floor*1.5/.8)/100)
    track=track_mohm(length_mm,preferred,um,t)
    loss=track+v
    assert loss<=budget_mohm+1e-10
    assert preferred*.8>=2*floor-1e-10
    return dict(fit=True,via_mohm=v,drop_width_mm=w,area_width_mm=w2,
        mil2=mil,required_finished_mm=floor,minimum_drawing_mm=minimum,
        preferred_drawing_mm=preferred,series_mohm=loss,conductor_mV=loss*i,
        heat_mW=loss*i*i,extra_gap_per_edge_mm=.10*preferred,
        max_length_at_old_mm=old_mm*.8*um*remaining/(2*1000*rho(t)))


def examples():
    q=[dict(um=um,t_C=t,barrel_um=p,via_mohm=via_mohm(p,t=t),
          comparison=target(.1,500,296.1566,um,.8,3,p,t),
          trial_drop_mV=.1*(3*via_mohm(p,t=t)+track_mohm(296.1566,.8,um,t)))
       for t in (70,80,100) for um in (30,60) for p in (15,18,20)]
    curves=[]
    for amps,area in [(2,75),(5,225)]:
        for um in (30,60):
            width=area*.0254**2*1000/um
            curves.append(dict(current_A=amps,area_mil2=area,copper_um=um,
                        equal_area_mm=width,twice_drawn_mm=width*2/.8))
    return dict(cross_sections=curves,rail_replay=q)
