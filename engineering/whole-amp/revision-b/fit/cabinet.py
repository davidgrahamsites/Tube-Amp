"""One coupled fit study. No board coordinates or manufacturing output."""
from itertools import permutations,product
from math import sqrt,isclose
import json
import cabinet_data as data
from envelopes import block,boxes,offset,compare,radial,speaker_gap,swept,expand,check_math

# Rear view, millimeters. Origin at drawing bottom left on the back of the baffle.
# The 6 mm plate moves the driver back. Do not count it twice.
SPEAKERS={
    'Cajun96':(264,190,128.4,6,102.5),
    'Cajun109':(264,190,128.4,6,115.2),
    'Seventy80':(264,190,154.5,0,119)}
FRONT=3.
GAP=5.
REAR_LIMIT=155.
LRS=(100,31,83)    # 99 x 30 x 82, 1 mm added per overall dimension
AUX=(88,88,54)     # Maximum, including 3 mm for mounting hardware


def tower(d,zt=295):
    a=block((10,5,10),d['t1'])
    u=block((10,5,a[5]+5),AUX)
    o=block((10,5,zt-5-d['ot'][2]),d['ot'])
    return dict(T1=a,AUX=u,OT=o)


def tank(across):
    # Preserve a cable strip over the full long edge. Its own ends abut the tank.
    if across:return block((308.5,5,5),(149.5,60,36.5)),block((308.5,65,5),(149.5,40,36.5))
    return block((398,5,5),(60,149.5,36.5)),block((358,5,5),(40,149.5,36.5))


def balance(mains,speaker,size):
    # Between T1 and the speaker. Solve equal left and radial clearances.
    lo=mains[3]-100
    hi=speaker[0]-size[0]
    for _ in range(64):
        x=(lo+hi)*.5
        q=block((x,10,10),size)
        if x-mains[3]<radial(q,*speaker[:3]):lo=x
        else:hi=x
    assert isclose(x-mains[3],radial(q,*speaker[:3]),abs_tol=1e-7)
    return q,x-mains[3]


def tilt(d,speaker):
    t=tower(d)['T1']
    out=[]
    for size in permutations((80,63,68)):
        q,g=balance(t,speaker,size)
        reference=next(a for a in d['ref'] if a['side']=='mains' and a['speaker_radius_mm']==speaker[2] and tuple(a['box_mm'])==size)
        assert (g>0)==reference['body_clears']
        if g>0:assert isclose(g,reference['best_equal_gap_mm'],abs_tol=1e-5)
        cases=[]
        for dx,dz,db,ds in product((-3,3),(-3,3),(0,1),(0,1)):
            s=(speaker[0]+dx,speaker[1]+dz,*speaker[2:])
            # Add to both faces, no supplier tolerance asserted.
            m=expand(q,db)
            cases.append(min(boxes(expand(t,ds),m),speaker_gap(m,s)))
        out.append(dict(size=size,left=q[0],gap=g,extreme=min(cases)))
    return out


def tray_case(d,s,h,y):
    z=h-85
    t=block((14,y,z),d['frame'])
    assert t[3]==454
    # Negative radial clearance is the interference in rear elevation.
    def window(r):
        return 2*sqrt(max(0,r*r-(z-s[1])**2))
    a=6 if s[3] else 0
    r=s[2]
    g=z-s[1]-r
    assert isclose(g,radial(t,*s[:3]))
    stack=130-15+24.88
    return dict(z=z,y=y,radial=g,full_cylinder=speaker_gap(t,s),
         across_at_z=window(r),across_plus_5=window(r+5),
         straight_pull=speaker_gap(swept(t,170),s),
         depth_to_pass=s[4]+5-y,
         maximum_radius_over_body=z-s[1]-5,
         maximum_tray_height=h-s[1]-r-5,
         guard_rear=y+stack,guard_to_wood=155-y-stack,front_to_adapter=y-a,
         exact_depth_plus_two_5mm_gaps=a+5+stack+5,
         top_stud_z_if_210_square=s[1]+105,clear_above_stud_axis=z-s[1]-105)


def shelf(d,s):
    out={}
    for variant,parts in d['shelves'].items():
        study={k:offset(b,(14,3,295)) for k,b in parts.items()}
        gaps={k:speaker_gap(b,s) for k,b in study.items()}
        pull={k:speaker_gap(swept(b,170),s) for k,b in study.items()}
        out[variant]=dict(gap=gaps,pull=pull,blocked=[k for k,g in gaps.items() if g<0],
             min_gap=min(gaps.values()),minimum_z=min(b[2] for b in study.values()))
    return out

def assembly(d,speaker,source='behind',across=True,turn='low',trial=0,fx=385):
    # Sensitivities only. No shield, support thickness or thermal approval.
    mh=(63,80,68) if turn=='low' else (80,63,68)
    mable=balance(tower(d)['T1'],SPEAKERS['Cajun109'],mh)[0]
    t,c=tank(across)
    parts=dict(**tower(d),Mable=mable,tank=t,RCA=c,tray=block((14,3,295),d['frame']))
    if source=='behind':
        parts['control24']=block((280,120.2,110),LRS)
    elif source=='side':
        parts['control24']=block((426,10,67),(31,83,100))
    else:raise ValueError(source)
    if trial:
        # Same two trial cans and four-pole fuse carrier as CB-151.
        # Wrap the stud and reserved terminal zone in each solid for a conservative trial.
        # 26 + 87.5 + 25 mm. Rear-facing terminals. 75.2 mm includes DIN support projection.
        parts.update(canLow=block((403,5,134),(52,138.5,52)),
                     canHigh=block((403,5,194),(52,138.5,52)),
                     fuse=block((fx,5,46.5),(75.2,67.2,80)),
                     door=block((fx,72.2,46.5),(75.2,40,80)))
    raw=compare(parts,speaker)
    excluded=['tank / RCA','fuse / door']
    raw={k:v for k,v in raw.items() if k not in excluded}
    top={k:v for k,v in raw.items() if 'tray' not in k}
    lower={k:v for k,v in raw.items() if k!='tray / speaker'}
    # Assume a heat source on the near tray face as well as each transformer.
    hot={k:boxes(parts['control24'],parts[k]) for k in ('Mable','T1','OT','AUX','tray')}
    edges={k:dict(right=467-b[3],left=b[0],baffle=b[1],floor=b[2],
         to_160=160-b[4],to_155=155-b[4],top=380-b[5]) for k,b in parts.items()}
    return dict(solid=parts,edge_gaps=edges,baseline_gaps=raw,
       collisions=[k for k,v in raw.items() if v<0],
       below_five=[k for k,v in raw.items() if v<5-1.e-8],
       minimum_below_tray=min(top.values()),minimum_except_tray_driver=min(lower.values()),
       assumed_heat_sources=hot,screen_100=min(hot.values())-100,screen_150=min(hot.values())-150,
       pickup_strip_to_supply=boxes(c,parts['control24']))


def adverse(a,s,allowance):
    # Shift only the speaker axis. Expand parts at each face for the second screen.
    parts={k:expand(v,allowance) for k,v in a['solid'].items() if k!='tray'}
    checks={}
    for dx,dz in product((-3,3),repeat=2):
        shifted=(s[0]+dx,s[1]+dz,*s[2:])
        gaps=compare(parts,shifted)
        for k,g in gaps.items():
            if k in ('tank / RCA','fuse / door'):continue
            if g<checks.get(k,1e9):checks[k]=g
    return {k:v for k,v in sorted(checks.items(),key=lambda x:x[1]) if v<10}


def holder_range(s,base):
    rows=[]
    g=base['solid']
    for i in range(251):
        x=370+i/10
        h=block((x,5,46.5),(75.2,107.2,80))
        fixed={k:b for k,b in g.items() if k not in ['fuse','door','tray']}
        for_worst=min(speaker_gap(h,(s[0]+dx,s[1]+dz,*s[2:])) for dx,dz in product((-3,3),repeat=2))
        metal=min(boxes(h,b) for b in fixed.values())
        wall=467-h[3]
        limit=min(for_worst,wall,metal)
        rows.append(dict(x=x,axis=for_worst,nearest_body=metal,right=wall,gap=limit,
                         margin_pair=min(for_worst,wall)))
    good=[v for v in rows if v['gap']>=5-1e-8]
    best=max(rows,key=lambda v:v['margin_pair'])
    return dict(n=len(rows),span=[rows[0]['x'],rows[-1]['x']],step=.1,
                 pass_x=[q['x'] for q in good],best=best,baseline=rows[150])


def run():
    check_math()
    d=data.load()
    records={}
    yMax=REAR_LIMIT-GAP-(130-15+24.88)
    assert isclose(yMax,10.12)
    for name,s in SPEAKERS.items():
        base=assembly(d,s,trial=1)
        study=holder_range(s,base)
        tuned=assembly(d,s,trial=1,fx=study['best']['x'])
        low=tower(d)['T1']
        rotated=block(low[:3],(d['t1'][1],d['t1'][0],d['t1'][2]))
        tall=tray_case(d,s,380,3)
        assert isclose(tall['radial'],105-s[2])
        assert tall['full_cylinder']==tall['straight_pull']<0
        assert 'tray / speaker' in base['collisions']
        records[name]=dict(speaker=s,trial=base,holder=study,tuned=tuned,tuned_adverse=adverse(tuned,s,0),tuned_plus=adverse(tuned,s,1),axis_only=adverse(base,s,0),
            plus1=adverse(base,s,1),alternative_side=assembly(d,s,'side',trial=1),
            original_tank=assembly(d,s,across=False,trial=1),
            wide_mable=assembly(d,s,turn='wide',trial=1),other_mable=tilt(d,s),
            rotated_T1_gap=speaker_gap(rotated,s),shelf=shelf(d,s),
            tray=[tray_case(d,s,h,y) for h,y in product((380,383),(3,7,yMax))],
            lower_depth_if_behind_5=s[4]+GAP+31+GAP,
            height_study=[dict(axis_z=z,inside=h,maximum_basket_radius=h-85-z-5,
                                 maximum_height=h-z-s[2]-5) for h,z in product((380,383),(187,190,193))])
    q=records['Cajun109']
    assert min(q['tuned_adverse'].values())>=5-1e-8 and min(q['tuned_plus'].values())<5
    assert not records['Seventy80']['holder']['pass_x']
    assert q['trial']['collisions']==['tray / speaker']
    assert q['trial']['minimum_except_tray_driver']>4.999999
    assert q['alternative_side']['minimum_except_tray_driver']<0
    assert q['trial']['screen_100']>=0 and q['trial']['screen_150']<0
    assert isclose(q['lower_depth_if_behind_5'],156.2)
    assert isclose(q['trial']['edge_gaps']['tank']['to_160'],95)
    assert isclose(q['original_tank']['edge_gaps']['tank']['to_160'],5.5)
    assert len(q['other_mable'])==6
    for x in records.values():
        assert all(v['min_gap']<0 for v in x['shelf'].values())
    final=dict(hardware_verified=False,fit_approved=False,drill_release=False,
        unit='mm',frame='Drawing rear view. X right, Y rear from baffle, Z up. No mounting coordinates.',
        reference='380 high and 468 wide on drawing only. Keep reported 383 and 467 separate. Neither 155 nor 160 applies over the entire back.',
        solids='Axis-aligned blocks except cylindrical speaker. Signed Euclidean gap when clear. Negative is least translation in the separating plane or along the speaker axis. Exclude tank/strip and fuse/door contact by intent.',
        limitations='Use the full frame diameter through depth. The driver starts after the adapter. Check ring and posts separately. Do not assume full cylinders or blocks match installed solids. No structure, wire bends outside explicit strips, heat, service or field approval.',
        extra_space=dict(tray_front_limit=yMax,adapter_gap_max=yMax-6,
                         flat_guard_to_wood=155-3-130-24.88,stepped_guard_to_wood=155-3-130+15-24.88,
                         stepped_inside=130-15-4,floor_usable_width_if_centered=(467-440)/2),
        source_sha256=d['sha256'],speakers=records)
    (data.E/'cabinet.json').write_text(json.dumps(final,indent=1,allow_nan=False)+'\n')
    for name,r in records.items():
        print(name,r['trial']['collisions'],r['trial']['minimum_except_tray_driver'],r['alternative_side']['collisions'],r['holder']['best'])
    return final


if __name__=='__main__':run()
