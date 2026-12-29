"""Check two rear contacts on the 75 mm profiles, in the drawing coordinate system."""
import numpy as np
import tray


def geometry(s,design,width_factor):
    assert 0<width_factor<=1
    # Reuse the pad footprint and wall mesh only. Discard the solid plate trial.
    trial=tray.package(s,'wide')
    cfg=s.spec['bridge_trial']
    channel=s.spec['channels']['pads']
    nominal,shift=channel['conductivity_W_mK']
    frame=s.data['chassis']
    box=trial['outer_xyz_mm']
    h=frame['sink_height']
    inside_y=box[1]-frame['wall']
    inside_z=box[2]-s.data['fit']['settings']['top_reserve']
    cz=cfg['plate_center_z_mm']
    pad_y=inside_y
    x_pocket=s.data['fit']['pocket'][2]
    bands={}
    for key in tray.ORDER:
        x0,y0,x1,y1=s.fit['boxes_mm'][key]
        width,height,depth=s.spec['catalog']['profiles'][key]['width_height_depth_mm']
        assert np.allclose([x1-x0,h,y1-y0],[width,height,depth])
        cfg_tip=design['profiles'][key]
        free=cfg_tip['pad_free_mm']
        assert channel['thickness_mm'][0]<=free<=channel['thickness_mm'][1]
        gap=round(pad_y-y1,6)
        assert 0<gap<free
        mid=(x0+x1)/2
        pw,ph=trial['centers'][key]['pad_mm']
        left,right=mid-pw/2,mid+pw/2
        lo,hi=cz-ph/2,cz+ph/2
        assert x_pocket<x0<left<right<x1 and frame['wall']<cz-h/2<lo<hi<cz+h/2<inside_z
        # Approximate equally spaced centerlines, leaving the outer two fins unused.
        n=cfg_tip['drawn_fins']
        land=cfg_tip['effective_width_mm']*width_factor
        pitch=width/(n-1)
        bands[key]=[(x0+i*pitch,land,cz,ph)for i in range(1,n-1)]
        assert land<pitch and all(left<x-land/2<x+land/2<right for x,*_ in bands[key])
        area=ph*land*(n-2)
        pad=gap*1000/((nominal-shift)*area)
        metal=depth*1000/(cfg['metal_k_W_mK']*area)
        trial['centers'][key]=dict(pad_mm=[pw,ph],x_mm=[left,right],z_mm=[lo,hi],
            y_mm=[y1,pad_y],free_mm=free,gap_mm=gap,compression_pct=100*(1-gap/free),
            used_tips=n-2,land_mm=land,pitch_mm=pitch,area_mm2=area,
            coverage_pct=100*area/(pw*ph),pad_K_W=pad,metal_K_W=metal,branch_K_W=pad+metal,
            illustrative_tip_force_N=area*1.e-6*6894.757293168*cfg['support_pressure_example_psi'])
    trial['end_gaps_mm']=[cz-h/2-frame['wall'],inside_z-(cz+h/2)]
    return trial,bands
