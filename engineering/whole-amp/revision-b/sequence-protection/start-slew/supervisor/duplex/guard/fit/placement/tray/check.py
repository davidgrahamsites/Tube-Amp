"""Check coupled tray and driver reservations and retain all failure controls."""
from volume import *
from controls import scan
from space import tests,threshold
from hashlib import sha256

def pilot(p,s,depth):
    # Choose a higher location to separate the new bay from the 24 V supply.
    front=s[4]+6
    body=block((120,front,163),(130,40,100))
    trial=expand(body,1)
    parts={k:boxes(trial,expand(v,1))for k,v in p.items()}
    return dict(box=body,nearest=min(parts.values()),neighbor=min(parts,key=parts.get),
        gap_to_24V=parts['control'],speaker=speaker_gap(envelope(body,1),s),
        rear=depth-trial[4],need=trial[4]+5)

def inspect(p,s,dep,rim,step=False):
    detail=step_review(p,s)if step else assess(p,s,1,rim,dep)
    tray=p['tray']
    guard=tray[1]+115+24.88
    cover=dep-guard-1
    assert cover>=5-1e-8
    assert not detail['hits'],detail['hits']
    out={k:speaker_gap(envelope(v,1),(*s[:4],300))for k,v in p.items()}
    blocked={k:v for k,v in out.items()if v<5-1e-7}
    pull=swept(expand(tray,1),170)
    clear={k:boxes(pull,expand(v,1)) for k,v in p.items()if k!='tray'}
    assert min(clear.values())>=5-1e-8
    assert speaker_gap(envelope(swept(tray,170),1),s)>=5-1e-8
    tank_gap=min(boxes(swept(expand(p['tank'],1),160),expand(v,1))for k,v in p.items()if k not in ('tank','RCA'))
    assert tank_gap>=5 and s[1]-3-s[2]-p['tank'][5]-1>=5-1e-7
    heat={k:boxes(expand(p['control'],1),expand(p[k],1))for k in (*HOT,'ac','branch','fuse','canLow')}
    assert min(heat[k]for k in (*HOT,'ac','branch'))>=150
    return dict(detail=detail,driver=s,depth=dep,parts=p,rear_guard=guard,cover_gap=cover,
        tray_pull=min(clear.values()),driver_pull_blockers=blocked,tank_pull=tank_gap,heat=heat,
        driver_axis_to_supply=hypot(p['control'][0]-1-s[0]-3,s[1]-3-p['control'][5]-1),
        short_pilot=pilot(p,(*s[:4],102.5),dep),deep_pilot=pilot(p,(*s[:4],115.2),dep)) if s[2]>110 else dict(detail=detail,driver=s,depth=dep,parts=p,cover_gap=cover,
        tray_pull=min(clear.values()),driver_pull_blockers=blocked,tank_pull=tank_gap,heat=heat)

def source_checks():
    a=read(L/'evidence/fit.json')
    assert FRAME['outer_xyz']==[440,130,85] and FRAME['rear_step']==15
    assert a['z']['floor_to_power_tail_mm']==6
    assert CONF['power']==[30.5,3.25,12.6] and CONF['main']==[30.5,3.25,64.4]
    assert REG['cabinet']['user_measurements']['A_rear_clear_width_mm']==467
    b=read(L/'build-review/evidence/access.json')
    assert b['holes']==14
    for layer in ('main','power'):
        outline=PROFILE[layer]['outline_mm']
        assert min(pt[1] for pt in outline if pt[1]>0)>=104
        assert max(pt[0]for pt in outline)==398
    assert min(y for x,y in PROFILE['power']['outline_mm'] if y)>104
    assert CONF['tail_below_board']==3 and CONF['thickness']==1.6
    out=[]
    for H,h,n in product((380,383),(85,117),CAB):
        x,z,r,face,rear=CAB[n]['speaker']
        tray=(14,3,H-h,454,133,H)
        # Front strip of the uncut power substrate spans the axis for the full depth shown.
        board=block((44.5,6.25,H-h+11),(398,105,1.6))
        tail=block((44.5,6.25,H-h+8),(398,105,3))
        out.append(dict(height=H,tray=h,speaker=n,wall=speaker_gap(tray,CAB[n]['speaker']),
             substrate=speaker_gap(board,CAB[n]['speaker']),tails=speaker_gap(tail,CAB[n]['speaker']),
             radial_relief=z+r+5-H+h,adverse=z+r+9-H+h))
    assert all(t['substrate']<0 for t in out)
    return out

def calculate():
    center=(264,190,128.4,6,115.2)
    shifted=(263.7,181,128.4,6,115.2)
    tangent=(263.75,180.9,128.4,6,115.2)
    floor=ORIGINAL['tank'][5]+1+5+128.4+3
    assert abs(floor-180.9)<1e-7
    ceil=floor+3+128.4+5+1+117
    assert abs(ceil-435.3)<1e-7
    cases=dict(center=inspect(primary(444.4),center,157.88,6),
        flat_minimum=inspect(option(435.3),tangent,157.88,6),
        flat=inspect(option(),shifted,158,6),
        stepped=inspect(stepped(),shifted,155,3,True),
        small=inspect(rearrange(),(264,150.5,103.5,3,83),155,3))
    fail=step_review(stepped(436),shifted)
    assert fail['min']<5
    assert not step_review(stepped(436),tangent)['hits']
    tests_inlet=tests()
    threshold_test=threshold()
    assert all(r['state']=='excluded' for rows in threshold_test.values() for r in rows)
    for k,c in cases.items():
        x,z,r,*_=c['driver']
        if k!='small':
            short=(*c['driver'][:4],102.5)
            short_result=step_review(c['parts'],short)if k=='stepped' else assess(c['parts'],short,1,6,c['depth'])
            assert not short_result['hits']
            c['short_checks']=short_result
        # Replay both speaker mounting radii without guessing any installed hardware.

        offset_mm=hypot(x-264,z-190)
        c['hardware']=dict(cutout_radius_limit=135-offset_mm,
             plate_margin=min(SUPPORT-hypot(w+3,w+3)-6 for w in [105,147/sqrt(2)]),
             stud_to_driver=min(hypot(x-(264+i*w),z-(190+j*w))-r-6
                                for w,i,j in product([105,147/sqrt(2)],[-1,1],[-1,1])))
        assert c['hardware']['plate_margin']>=0
        assert c['hardware']['stud_to_driver']>=0
        assert c['hardware']['cutout_radius_limit']>=(115.95 if k!='small' else 89.25)
        c['tray_gap']=speaker_gap(envelope(c['parts']['tray'],1),c['driver'])
        c['tank_gap']=speaker_gap(envelope(c['parts']['tank'],1),c['driver'])
        c['holder_projection']=max(0,c['parts']['control'][3]-c['parts']['fuse'][0])*max(0,c['parts']['control'][4]-c['parts']['fuse'][1])/9800
        c['terminal_strip_mm']=c['parts']['guard'][4]-c['parts']['control'][4]-2
        c['terminal_overlap_mm']=c['parts']['control'][4]-c['parts']['guard'][1]
    neg_ring=assess(primary(383),center,1,6,155)
    for k,c in cases.items():
        print(k,c['detail']['min'],c['hardware'],c['tray_gap'],c['tank_gap'],c['holder_projection'],c['tank_pull'],c['tray_pull'],c['driver_axis_to_supply'] if k!='small' else '')
        if k!='small':
            assert c['short_pilot']['nearest']>=5 and c['short_pilot']['rear']>=5
            assert c['deep_pilot']['nearest']>=5 and c['deep_pilot']['rear']<5
    return dict(units='mm',accepted=False,hardware_verified=False,baseline=source_checks(),controls=scan(),
        cases=cases,inlet_threshold=threshold_test,adverse_436=fail,existing=neg_ring,inlet=tests_inlet,heights=[floor,ceil])
if __name__=='__main__':
    result=calculate()
    src=[D/f for f in ['controls.py','volume.py','space.py','check.py']]+[D.parent/f for f in ['evidence/check.json','trial.py','inside.py']]
    src+=[REV/'fit/envelopes.py',REV/'evidence/cabinet.json',W/'mechanical/fit-register.json',W/'three-board-layout/chassis.json']
    src+=[L/f for f in ['panel-space/evidence/panel.json','panel-space/evidence/mating.json','build-review/evidence/profiles.json','build-review/evidence/access.json','fit/trial.json','evidence/fit.json']]
    result['hashes']={str(k.relative_to(W)):sha256(k.read_bytes()).hexdigest()for k in src}
    target=D/'evidence/fit.json'
    body=json.dumps(result,indent=1,allow_nan=False)+'\n'
    if sys.argv[1:]==['--record']:target.write_text(body)
    assert target.read_text()==body

