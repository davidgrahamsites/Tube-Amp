"""CB-083/084. Count startup time and energy using the voltage at the actual bypass detector."""
from itertools import product
from math import ceil
import json

import numpy as np

import low_line_rail as rail
from output_thermal_budget import RESULTS, read


def startup(raw, precharge, limit, threshold, scale, *, feed_scale=1.05, drop=5., switches=3., legacy=False, resolution=.25, extra_load_A=0.):
    cap=CAP_F
    fixed=900*feed_scale
    resistor=precharge*scale
    # Four films at maximum capacitance. Keep CB-082's conservative four leakage allowances.
    loss_per_V=rail.bleed_mA(rail.CAND,1)/1000 + 1/(324490*.999)-1/330490+1/940000
    switch_at=raw-(drop if legacy else 0)-threshold
    bounds=sorted({0.,60.,300.,310.,min(310.,max(0.,switch_at))})
    seconds=pass_J=pre_J=pass_peak=pre_peak=gate_peak=0.
    targets={}
    for lo,hi in zip(bounds,bounds[1:]):
        pre=resistor if lo<switch_at else 0.
        resistance=fixed+switches+pre
        v=np.linspace(lo,hi,1+ceil((hi-lo)/resolution))
        current=np.minimum(limit,np.maximum(0,(raw-drop-v-5.5)/resistance))
        available=current-.0025-extra_load_A-loss_per_V*v
        if min(available)<=0:
            break
        weight=cap/available  # dt / dV
        seconds+=float(np.trapezoid(weight,v))
        pp=current**2*pre
        # Assign all available device voltage to the pass element; the series sense drop would reduce this.
        vds=np.maximum(0,raw-drop-v-resistance*current)
        dissipation=current*vds
        pass_J+=float(np.trapezoid(dissipation*weight,v))
        pre_J+=float(np.trapezoid(pp*weight,v))
        pre_peak=max(pre_peak,float(max(pp)))
        pass_peak=max(pass_peak,float(max(dissipation)))
        gate_peak=max(gate_peak,float(max(vds)))
        targets[hi]=seconds
    return dict(raw_V=raw,precharge_ohm=precharge,limit_mA=1000*limit,
                bypass_threshold_V=threshold,precharge_scale=scale,feed_scale=feed_scale,drop_V=drop,switches_ohm=switches,
                time_60_s=targets.get(60.),time_300_s=targets.get(300.),time_310_s=targets.get(310.),
                bypass_s=targets.get(switch_at),max_pass_V=gate_peak,pass_peak_W=pass_peak,
                pass_J_to_last_target=pass_J,precharge_peak_W=pre_peak,precharge_J_to_last_target=pre_J)


CAP_F=read('tight-cutoff')['starts'][0]['cap_uF']*1e-6


if __name__=='__main__':
    limits=(.02673,max(read('guarded-cutoff')['limit_range_mA'])/1000)
    rows=[startup(raw,pre,limit,threshold,scale,feed_scale=feed,drop=drop) for raw,pre,limit,threshold,scale,drop,feed in
          product((340,390,440,550),(8200,6800),limits,(135,140,145),(.93,1.07),(0,5),(.95,1.05))]
    controls=[startup(raw,8200,limits[0],140,1.05,switches=2*rail.AQV['ron_hot_assumed'],legacy=True)
              for raw in (340,390,440)]
    fine=startup(440,6800,limits[0],135,1.07,resolution=.025)
    interior=[startup(raw,pre,limits[0],135,1.07) for raw,pre in product(range(340,441),(8200,6800))]
    result=dict(interior=interior,cap_uF=CAP_F*1e6,controls=controls,fine=fine,rows=rows)
    (RESULTS/'precharge-stress.json').write_text(json.dumps(result,indent=1)+'\n')
