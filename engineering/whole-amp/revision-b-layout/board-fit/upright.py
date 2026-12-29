"""Read the signed access trial and compare its eight panel headers with Molex drawings."""
from itertools import combinations
from math import hypot, sqrt
from pathlib import Path
import csv,json,re,sys
from shapely.geometry import box
import native as n

SRC=n.D/'upright-inputs.json'
OUT=n.D/'upright.json'
ID=n.L/'lid-room/evidence/project.json'
PCB=n.L/'access-review/main/Main_B.kicad_pcb'
SCH=PCB.with_name('18_headers.kicad_sch')
WIRING=n.W/'revision-b/evidence/wire-map.json'
HI=n.W/'harness-integration'
DRAWING=HI/'evidence/molex-housing-rev-a.pdf'
REG=n.C/'candidate-register.csv'
FILMS=n.W/'revision-b/drawings/main_parts.py'
FORM=n.L/'capture/patterns.py'
REFS=['J101'+s for s in '12345679']
FP='Molex_Micro-Fit_3.0_43045-0412_2x02_P3.00mm_Vertical'
MODEL='$'+'{KICAD10_3DMODEL_DIR}/Connector_Molex.3dshapes/'+FP+'.step'
SOURCE=[SRC,ID,PCB,SCH,WIRING,n.TRIAL,n.SHELL,n.PARTS,FILMS,FORM,REG,DRAWING,
        HI/'mating-geometry.json',HI/'wire-dressing.json',HI/'wire-candidates.json',
        HI/'connector-contract.json',n.D/'native.py',Path(__file__).resolve()]
def q(v):return round(v,6)
def xy(t):return [q(z)for z in t]
def props(h):return {r[1]:r[2]for r in n.children(h,'property')}

def pattern(a):
    """Rotate the component-side 04 print 180 degrees. Pad 1 then sits at the origin."""
    p=a['B']
    pins=[[0,0],[p,0],[0,p],[p,p]]
    pegs=[[-a['peg_dx'],p+a['peg_dy']],[a['C']-a['peg_dx'],p+a['peg_dy']]]
    assert pegs==[[-3,3.94],[6,3.94]] and pins[-1]==[3,3]
    return pins,pegs

def validate(h,m,a):
    pads=list(n.children(h,'pad'))
    assert len(pads)==6 and len(n.child(h,'at'))==3 and n.child(h,'layer')[1]=='F.Cu'
    assert h[1]=='Connector_Molex:'+FP and '43045-0414'in n.child(h,'descr')[1]
    model,=n.children(h,'model')
    assert model[1]==MODEL
    for k,x in [('offset','0'),('rotate','0'),('scale','1')]:
        assert n.child(n.child(model,k),'xyz')[1:]==[x]*3
    holes=sorted([list(n.point(z,'at'))for z in pads if not z[1]])
    pins,pegs=pattern(a)
    assert holes==pegs
    nets={}
    for z in pads:
        assert n.point(z,'size')==((1.5,1.5)if z[1]else (1.02,1.02))
        assert n.child(z,'layers')[1:]==['*.Cu','*.Mask']
        assert list(map(float,n.child(z,'drill')[1:]))==[a['hole']]
        if not z[1]:
            assert z[2:4]==['np_thru_hole','circle'] and not n.child(z,'net')
            continue
        i=int(z[1])
        assert z[2:4]==['thru_hole','roundrect'if i==1 else 'circle']
        assert list(n.point(z,'at'))==pins[i-1]
        net=n.child(z,'net')[1]
        if i==4:
            assert net=='unconnected-('+props(h)['Reference']+'-Pin_4-Pad4)'
            assert n.child(z,'pintype')[1]=='passive+no_connect'
            net='-'
        nets[i]=net
    assert m['type']=='MF4' and [nets[i]for i in range(1,5)]==m['contacts']
    return pins,pegs

def envelope(a,b,t):
    """Return a conservative box and an independent narrow lock projection."""
    x=(a['B']-a['A'])/2-a['edge_step']
    X=a['B']-x
    y=-a['front']
    Y=y+b['latched_depth']
    l=(a['B']-b['latch_width'])/2
    return dict(bare=xy([x,y,X,y+a['depth']+a['ramp']]),mated=xy([x,y,X,Y]),
        lock=xy([l,y+a['depth'],a['B']-l,Y]),stress=xy([x-t['side_extension'],
        y-t['front_extension'],X+t['side_extension'],Y+t['rear_extension']]))

def shift(rect,x,y):
    return xy([p+offset for p,offset in zip(rect,[x,y,x,y])])

def project(ref,parts,rects,neighbors):
    x,y=parts[ref]['at']
    env={k:box(*shift(r,x,y)) for k,r in rects.items()}
    assert xy(parts[ref]['body'])==xy(env['bare'].bounds)
    rear=env['mated'].bounds[-1]
    nearby=[];contacts={}
    for tag,f in parts.items():
        if tag==ref or not f['yard']:continue
        target=box(*f['yard'])
        nearby.append([q(target.distance(env['mated'])),tag])
        if target.disjoint(env['stress']):continue
        hits={k:xy(target.intersection(shape).bounds) for k,shape in env.items()
              if target.intersection(shape).area>0}
        data=dict(overlap_xy=hits,fab_gap_y=q(f['body'][1]-rear),
                  courtyard_gap_y=q(f['yard'][1]-rear),stress_gap_y=q(f['yard'][1]-env['stress'].bounds[-1]))
        if tag in neighbors:
            l,w,h=neighbors[tag]['max_LWH']
            x1,y1,x2,y2=f['body']
            body=box((x1+x2-w)/2,(y1+y2-l)/2,(x1+x2+w)/2,(y1+y2+l)/2)
            assert abs((y1+y2)-2*f['at'][1]+neighbors[tag]['native_pitch'])<1e-6
            assert body.bounds[0]<env['lock'].bounds[2] and body.bounds[2]>env['lock'].bounds[0]
            data.update(centered_max=xy(body.bounds),max_height=h,
               max_body_gap_y=q(body.bounds[1]-rear),max_body_stress_gap_y=q(body.bounds[1]-env['stress'].bounds[-1]))
        contacts[tag]=data
    return dict(bounds={k:xy(z.bounds)for k,z in env.items()},near=min(nearby),neighbors=contacts)

def wire(lead,outer,radius,direction=(-1,-1)):
    """Bound centerline separation along parallel quarter turns in planes through each wire."""
    u,v=direction
    pitch=min(abs(v*(a-c)-u*(b-d))/hypot(u,v) for (a,b),(c,d) in combinations(lead,2))
    return dict(pitch=q(pitch),edge_gap=q(pitch-outer),advance_y=q(radius*v/hypot(u,v)))

def height(s,cfg,shell):
    wi=n.read(HI/'wire-dressing.json')
    cr=n.read(HI/'connector-contract.json')
    cand=n.read(HI/'wire-candidates.json')
    h,t,a=s['header'],s['terminal'],s['plug']
    assert wi['relaxed_wire_minimum_mm']==wi['planning_policy']['axial_reservation_mm']==t['T']
    assert wi['planning_policy']['direction']==[0,-1,0]
    assert cr['candidate']['contact']==t['part'] and cr['candidate']['housing']==a['part']
    assert cr['wire_tool_limits']['insulation_diameter_max_mm']==t['max_OD']
    c,=[z for z in cand['candidates']if z['expected_dimension_screen']]
    od=c['nominal_od_mm']+cand['outside_diameter_tolerance_mm']
    assert cand['selected_wire'] is None and q(od)==1.72 and q(od)<=t['max_OD']
    z=cfg['main'][2]; wall=shell['wall']; top=cfg['top_reserve']
    cap=shell['outer_xyz'][2]-wall-z
    H=max(h['catalog_mated'],a['vertical_mated'])+a['drawing_2_place_pm']
    straight=H+t['T']
    d=t['max_OD']
    by_radius={}
    for r in s['trial']['turn_radius']:
        full=z+wall+top+straight+r+d/2
        by_radius[str(r)]=dict(required_outside=q(full),wire_candidate=q(full-(d-od)/2),
            margins={str(u):q(u-full)for u in s['trial']['outside_height']})
    return dict(raw_space=q(cap),stress_mated=q(H),raw_gap=q(cap-H),with_reserve=q(cap-H-top),
             only_straight=q(z+wall+top+straight),bend=by_radius)

def study():
    rec=n.read(ID);s=n.read(SRC);a=s['header'];b=s['plug'];cfg=n.read(n.TRIAL);sh=n.read(n.SHELL)
    assert rec['replay'] and not any(rec[k] for k in ['release','operation_authorized','hardware_verified'])
    assert rec['headers']==REFS and rec['trial_part']==s['china']['mpn']==a['part']
    assert n.sha(PCB)==rec['readback']['board_hash']==rec['candidate']['main/'+PCB.name]
    assert n.sha(SCH)==rec['candidate']['main/'+SCH.name]
    assert n.sha(DRAWING)==n.read(HI/'mating-geometry.json')['sources'][1]['sha256']
    assert q(s['china']['offer_CNY']*s['china']['minWholeNumber'])==s['china']['encaptionPrice']
    with n.PARTS.open(encoding='utf-8-sig')as src:
        choices={z['ref']:z['mpn']for z in csv.DictReader(src)if z['board']=='main'}
    assert all(choices[k]==u['part']for k,u in s['neighbors'].items())
    assert choices['R6']=='MF0207FTE52-15K' and "12,(13.5,4.5)"in FORM.read_text()
    assert "'R76QF0470DQ00J','470p',10,13.2,4.2,9.1"in FILMS.read_text()
    with REG.open(encoding='utf-8-sig')as src:
        line,=[z for z in csv.DictReader(src)if z['mpn']==choices['C16']]
    assert '12x10x4.5 mm nominal'in line['notes'] and '±1 mm'in line['notes']
    wir=n.read(WIRING)
    assert not wir['hardware_verified'] and not wir['assembly_released']
    raw=PCB.read_text()
    assert float(re.search(r'\(general\s+\(thickness ([0-9.]+)\)',raw)[1])==cfg['thickness']==a['catalog_board']
    parts=n.footprints(raw); headers={}
    sch=n.parse(SCH.read_text());labs=[n.point(k,'at')for k in n.children(sch,'text') if k[1]==a['part']]
    assert len(labs)==len(REFS)
    symbols={props(k)['Reference']:k for k in n.children(sch,'symbol')}
    env=envelope(a,b,s['trial'])
    for text in re.findall(r'\n\t\(footprint .+?\n\t\)',raw,re.S):
        if FP not in text:continue
        h=n.parse(text);ref=props(h)['Reference'];rv=parts[ref]['value']
        k=symbols[ref];x,y=n.point(k,'at')
        assert (q(x-3.81),q(y+16.26))in labs and props(k)['Footprint']==h[1]
        assert props(k)['Value']==rv=='RV'+ref[-1]
        m=wir['interfaces'][rv]
        pins,pegs=validate(h,m,a)
        x,y=parts[ref]['at']
        data=project(ref,parts,env,s['neighbors'])
        data.update(contacts=m['contacts'],far_ends=m['far_ends'],
            pad1=[x,y],pins=[xy((x+i,y+j))for i,j in pins],locators=[xy((x+i,y+j))for i,j in pegs])
        headers[ref]=data
    assert sorted(headers)==REFS and 'Phoenix'in parts['J1018']['name']
    c=s['terminal']['max_OD']
    turn=wire(pins[:3],c,6)
    wallroom=cfg['main'][1]+min(row['pad1'][1]for row in headers.values())-sh['wall']
    turn.update(wall=q(wallroom-6/sqrt(2)-c/2),minus_two=q(wallroom-2-6/sqrt(2)-c/2))
    return dict(board=n.sha(PCB),sources={str(f.relative_to(n.W.parent)):n.sha(f)for f in SOURCE},
        units='mm',view='Main component side. +X right, +Y toward rear lock, +Z toward wire exit.',
        bounds='[Xmin, Ymin, Xmax, Ymax]. Local rectangles use pad 1. Per-header data use board coordinates.',
        nominal_ring=q((1.5-a['hole'])/2),finished_target=xy((a['hole']-a['hole_pm'],a['hole']+a['hole_pm'])),
        nominal_tail_below=q(a['tail']-cfg['thickness']),model=MODEL,local_rectangles=env,
        headers=headers,lid=height(s,cfg,sh),diagonal=turn,forward_control=wire(pins[:3],c,6,(0,-1)),
        hardware_verified=False,procurement=False,release=False,operation_authorized=False)

def tests(v):
    assert v['finished_target']==[.97,1.07] and v['nominal_ring']==.24 and v['nominal_tail_below']==1.58
    assert v['local_rectangles']['mated']==[-3.575,-2.47,6.575,8.34]
    rows={(k,r):t for k,b in v['headers'].items()for r,t in b['neighbors'].items()}
    assert {k:x['courtyard_gap_y']for k,x in rows.items()}=={('J1012','R6'):-.795,
        ('J1016','C16'):-.625,('J1017','C15'):-.725}
    assert all(set(x['overlap_xy'])=={'mated','lock','stress'} for x in rows.values())
    assert rows['J1016','C16']['max_body_gap_y']==-.125
    assert rows['J1017','C15']['max_body_stress_gap_y']==-.325
    assert v['lid']['bend']['6']['required_outside']==105.915 and v['lid']['with_reserve']==-1.29
    assert v['forward_control']['pitch']==0 and v['diagonal']['edge_gap']>.27
    assert wire(pattern(n.read(SRC)['header'])[0],1.85,6)['pitch']==0
    assert v['headers']['J1017']['far_ends'][0].endswith('1 (CCW)')
    assert sum(b['far_ends'][0].endswith('3 (CW)') for b in v['headers'].values())==7
    assert min(t['stress_gap_y']for t in rows.values())==-1.295
    assert v['lid']['bend']['6']['margins']['106']==.085 and v['lid']['bend']['9']['margins']['106']<0
    for key in ['peg_dx','peg_dy','C']:
        bad=dict(n.read(SRC)['header'])
        bad[key]+=.05
        try:pattern(bad)
        except AssertionError:continue
        raise AssertionError('Missed a locator displacement')

if __name__=='__main__':
    if not __debug__ or sys.argv[1:]not in ([],['--write'],['--local-model']):raise SystemExit('Use -B upright.py [--write | --local-model]')
    v=study();tests(v)
    if '--write'in sys.argv:OUT.write_text(json.dumps(v,sort_keys=True,indent=1,allow_nan=False)+'\n')
    assert n.read(OUT)==v
    if '--local-model'in sys.argv:
        model=Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels')/MODEL.split('/',1)[1]
        print(model,'present',model.is_file())
        assert model.is_file()==n.read(SRC)['installation']['referenced_STEP_present_at_review']
    print('upright.py',v['board'][:12],len(v['headers']),'headers, 3 projection holds. Minimum trial lid',v['lid']['bend']['6']['required_outside'],'mm.')
