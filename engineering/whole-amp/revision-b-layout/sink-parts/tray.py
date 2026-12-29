"""Custom passive plate alternatives. Keep the original tab axes. No holes are specified."""
import numpy as np

ORDER=('SK624','SK426')


def package(s,style):
    v=s.spec['bridge_trial']
    frame=s.data['chassis']
    assert frame['outer_xyz']==[440,130,85] and frame['wall']==2
    x,y,z=frame['outer_xyz']
    assert s.spec['channels']['pads']['thickness_mm'][0]<=v['pad_free_mm']<=s.spec['channels']['pads']['thickness_mm'][1]
    height=frame['sink_height']
    assert (z-height)/2>=frame['wall']
    k,tol=s.spec['channels']['pads']['conductivity_W_mK']
    plates={}
    for name in ORDER:
        l,front,r,rear=s.fit['boxes_mm'][name]
        dims=v['plates'][style][name]
        a,b,d=dims['size_mm']
        pw,ph=dims['pad_mm']
        clearance=y-frame['wall']-front-d
        ratio=1-clearance/v['pad_free_mm']
        assert 0<ratio<1 and pw<=a and ph<=b and front==s.fit['face_y_mm']
        axis=s.fit['tab_axes_mm']
        mid=axis['U4'] if name=='SK624' and style=='compact' else (l+r)/2
        xmin,xmax=mid-a/2,mid+a/2
        z0=v['plate_center_z_mm']-b/2
        assert l<xmin<xmax<r and d<rear-front and (z-height)/2<=z0 and z0+b<=(z+height)/2
        room={}
        for tag,t in s.data['fit']['tabs'].items():
            if t['sink']!=name:continue
            p=t['axis_mm']
            envelope=min(p-l,r-p)-t['side_room_mm']
            room[tag]=round(min(p-xmin,xmax-p)-envelope,6)
            assert room[tag]>0
        area=pw*ph*1.e-6
        plate=d*.001/v['metal_k_W_mK']/area
        pad=clearance*.001/(k-tol)/area
        plates[name]=dict(center_x_mm=mid,x_mm=[xmin,xmax],z_mm=[z0,z0+b],
               side_room_mm=room,y_mm=[front,front+d],pad_mm=[pw,ph],
               gap_mm=round(clearance,6),compression_pct=round(100*ratio,5),pad_area_m2=area,
               metal_K_W=plate,pad_K_W=pad,branch_K_W=plate+pad,
               uncut_g=a*b*d*1.e-6*v['metal_density_kg_m3'],
               pressure_example_N=area*6894.757293168*v['support_pressure_example_psi'])
    return dict(centers=plates,wall_mm=frame['wall'],outer_xyz_mm=[x,y,z],
                smooth_area_m2=round(2.e-6*(x*y+x*z+y*z),8))


def simple(s,fit):
    # Perfectly isothermal wall and one unshared path per block.
    v=s.spec['bridge_trial']
    out=[]
    for extra in v['additional_K_W']:
        p,q=[fit['centers'][k]['branch_K_W']+extra for k in ORDER]
        t=s.tabs((p,q,0.),s.add)
        max_wall=(s.board.goal-t)/s.groups.sum(axis=1)[:,None]
        limits={}
        for tap in (120,220):
            ids=np.flatnonzero(s.board.loads.mask(tap=tap))
            pos=np.unravel_index(max_wall[ids].argmin(),(len(ids),4))
            lowest=float(max_wall[ids][pos])
            limits[str(tap)]=dict(max_wall_K_W=lowest,limiting='U'+str(4+pos[1]),index=int(ids[pos[0]]),
                    required_h_W_m2K=1/(lowest*fit['smooth_area_m2'])if lowest>0 else None)
        targets={key:min(a-p,b-q,m)for key in ('primary','lower_coupling')
                  for a,b,m in [s.targets[key]]}
        out.append(dict(extra_K_W=extra,branch_K_W=[p,q],screen=limits,target_max_wall_K_W=targets))
    return out
