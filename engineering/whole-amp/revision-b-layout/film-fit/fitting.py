"""Inspect actual native bodies, the connector sweep and adverse center shifts after refill."""
from collections import defaultdict
from itertools import combinations
from math import hypot,dist
from pathlib import Path
import sys
from shapely.geometry import box,Point
from trial import V,E,M,BOARD,L,LOCK,sha,read
from place import FILMS,placements
import cuts
import mechanical as base

MODEL=base.model
FLAGS=dict(release=False,hardware_verified=False,operation_authorized=False)
OUT=L/'film-review'
Q=L/'board-fit'

def neighbors(bodies,shrouds,guide):
    def expanded(shape,t):
        a,b,c,d=shape.bounds
        return box(a-t,b-t,c+t,d+t)
    result={}
    for t in (0,.25,.50):
        cases={}
        fail=[]
        for k in FILMS:
            name=[]
            for group,envelopes in (('fixed',bodies),('sweep',shrouds)):
                for j,shape in envelopes.items():
                    if k==j:continue
                    gap=expanded(bodies[k],t).distance(expanded(shape,t))
                    name.append([gap,j,group])
                    if gap < guide:
                        fail.append([*sorted([k,j]),group,gap])
            cases[k]=[item for item in sorted(name)if item[0]<12.50]
            if not cases[k]:cases[k]=[min(name)]
        result[str(t)]=dict(minimum=min(rows[0][0] for rows in cases.values()),closest=cases,
                             failed_pairs=sorted({(q[0],q[1])for q in fail}))
    assert not result['0']['failed_pairs'] and not result['0.25']['failed_pairs']
    assert result['0.5']['failed_pairs']
    return result

def fit_bodies(pcb,parts,bodies):
    specs=read(V/'components.json')
    result={}
    for ref in placements():
        if not ref.startswith('R'):continue
        n=int(ref[1:])
        family='MF0207' if n in range(550,553) else ('MFR50S' if 508<=n<=543 else 'FMP200')
        item=specs[family]
        assert ref in item['references']
        l,d=map(sum,(item['length'],item['diameter']))
        p,q=[p for p in pcb.pads() if p.ref==ref]
        x,y=(p.x+q.x)/2,(p.y+q.y)/2
        w,h=(l,d) if p.y==q.y else(d,l)
        pitch=dist((p.x,p.y),(q.x,q.y))
        assert min(p.drill,q.drill)>sum(item['lead'])
        b=box(x-w/2,y-h/2,x+w/2,y+h/2)
        assert box(*parts[ref]['yard']).contains(b)
        bodies[ref]=b
        result[ref]=dict(family=family,pitch=pitch,maximum_case=b.bounds,free_run_per_end=(pitch-l)/2)
    for name in result:result[name]['nearest_case']=base.minimum(bodies[name],bodies,name)
    assert all(row['nearest_case'][0]>0 for row in result.values())
    return result

def board_fit(path):
    raw=path.read_text()
    pcb=base.adapter.load_board(path)
    parts=base.adapter.footprints(raw)
    bodies={k:box(*q['body']) for k,q in parts.items() if q['body']}
    film=read(MODEL.PAN)
    guide=film['recommended_neighbor_spacing_mm']
    maxcase=[a+b for a,b in zip(film['body_nominal_L_W_H_mm'],film['body_tolerance_plus_minus_mm'])]
    assert maxcase==[58,26,41] and guide==10
    limits=read(base.SPECS)
    baseline=read(base.BASE)
    pins=base.connectors(pcb)
    links,plugs=MODEL.terminal_envelopes(parts,pins,read(MODEL.SCOPE))
    assert set(links)==set(baseline['interfaces']) and len(pins)==26
    sqp=base.resistors(pcb,parts,bodies,limits)
    dimensions=fit_bodies(pcb,parts,bodies)
    lead_max=film['lead_nominal_diameter_mm']+film['lead_diameter_tolerance_plus_minus_mm']
    corner=hypot(*film['pitch_tolerance_plus_minus_mm'])/2
    holes=[]
    for ref,center in FILMS.items():
        x,y=center
        assert bodies[ref].equals_exact(box(x-29,y-13,x+29,y+13),1e-6)
        pads=[p for p in pcb.pads()if p.ref==ref]
        for p in pads:
            assert abs(abs(p.x-x)-26.25)<1e-6 and abs(abs(p.y-y)-5.10)<1e-6
            holes.append(p.drill)
    assert set(holes)=={1.8} and len(holes)==16
    pitch=dict(max_lead=lead_max,drill=holes[0],available_radius=(holes[0]-lead_max)/2,
               corner_radius=corner,minimum_zero_slack_hole=lead_max+2*corner,
               radial_shortfall=corner-(holes[0]-lead_max)/2,holes=len(holes))
    assert pitch['radial_shortfall']>0
    # Retain the drawn full-length projections as a second screen for leads under the plug.
    drawn={k:box(*q['body'])for k,q in parts.items() if q['body']}
    _,lead_sweeps,_=base.plug_motion(plugs,links,drawn,limits)
    stress,main,pairs=base.plug_motion(plugs,links,bodies,limits)
    mates,jst=base.jst_motion(pins,parts,links,bodies,stress,limits)
    for m in mates.values():
        assert min(m[k][0] for k in ('nearest_jst','nearest_phoenix','nearest_fixed'))>0
    for r in sqp:
        sqp[r]['nearest_mate']=base.minimum(bodies[r],{**stress,**jst},r)
        assert sqp[r]['nearest_mate'][0]>0
    interface=MODEL.slot_study(pcb,parts)
    assert sum(map(len,interface.values()))==20
    for k,rows in base.tidy(interface).items():
        for before,after in zip(baseline['slots'][k],rows,strict=True):
            for metric in ('length','width','gap_to_own_land','pad_air','ideal_surface_lower'):
                assert after[metric]==before[metric]
            assert after['nonowner_body'][0]>0,(k,after)
    # Treat the two 23 mm maximum cylinders as bounding squares for neighbor heat only.
    for ref in ('C29','C30'):
        g=bodies[ref].centroid
        bodies[ref]=box(g.x-11.5,g.y-11.5,g.x+11.5,g.y+11.5)
    gaps=neighbors(bodies,{**stress,**jst},guide)
    access=MODEL.withdrawal(plugs,parts)
    assert access['free_after_removal']>0 and access['C29_to_swept_wire']>0
    access['worst_c29_cylinder_gap']=stress['J1106'].distance(bodies['C29'].centroid)-11.5
    assert access['worst_c29_cylinder_gap']>0
    fixed=[]
    for ref,env in stress.items():
        for other,shape in drawn.items():
            if ref!=other and other.startswith('J'):
                fixed.append((env.distance(shape),ref,other))
    assert min(fixed)[0]>0,min(fixed)
    from place import LIMITED
    if not LIMITED:assert min(pairs[0][0],min(fixed)[0])>=.5
    tail=baseline['power_to_tails']
    assert tail-maxcase[2]>=5.5
    from tray import depth
    trial=depth(pcb,{k:bodies[k]for k in FILMS},stress)
    old_backup=[p for p in pcb.pads() if p.ref in ('R550','R551','R552')]
    heater=[p for p in pcb.pads() if p.ref in dimensions and dimensions[p.ref]['family']=='MFR50S']
    direct=min((dist((p.x,p.y),(q.x,q.y))-(p.size[0]+q.size[0])/2,p.ref+'.'+p.number,q.ref+'.'+q.number)for p in old_backup for q in heater)
    assert direct[0]>8
    checks=cuts.review(raw,pcb)
    checks['backup_to_heater']=direct
    if not LIMITED:
        assert checks['min_web']>=1.3
        for k in ('H1','H4','H6'):
            seat=trial['supports'][k]
            assert min(seat['nearest_hv_land'][0],seat['nearest_hv_track'][0])>=5.5
    return base.tidy(dict(candidate=sha(path),parent=LOCK,units='mm',**FLAGS,
                    tray=trial,interfaces={k:q['family']for k,q in links.items()},plugs=main,
                    plug_to_fixed_header=min(fixed),plug_pairs=pairs,jst=mates,extruded_leads=lead_sweeps,
                    isolation=checks,connector_slots=interface,access=access,
                    preceding_slots=baseline['slots'],prior_engagement=baseline['j1109']['assumed_engagement_before_removal'],
                    max_cases={k:bodies[k].bounds for k in FILMS},maximum_dimensions=maxcase,
                    recommendation=guide,center_displacement=gaps,lead_fit=pitch,
                    projected_resistors=dimensions,wirewound=sqp,tail_clearance=tail,
                    film_to_tail=tail-maxcase[2],above_required=tail-maxcase[2]-5.5,
                    references={str(k.relative_to(L.parents[2])):sha(k)for k in
                         [base.SPECS,base.BASE,MODEL.PAN,MODEL.SCOPE,MODEL.SWEEP,base.adapter.SHELL,
                          Path(base.__file__),Path(MODEL.__file__),Path(base.adapter.__file__),Path(cuts.__file__),
                          V/'screen.py',V/'tray.py',V/'place.py',V/'components.json',Path(__file__)]}))

if __name__=='__main__':
    from receipts import receipt
    if sys.argv[1:2]==['--probe']:
        board=Path(sys.argv[2])
        assert board.parent.parent.parent==L and board.parent.parent.name.startswith('.film-fit-')
        fit=board_fit(board)
        print('fitting.py',fit['plug_pairs'][0],fit['plug_to_fixed_header'],fit['isolation']['min_web'],flush=True)
        assert min(fit['plug_pairs'][0][0],fit['plug_to_fixed_header'][0])>=.50
        assert fit['isolation']['min_web']>=1.30
        sys.exit(0)
    assert __debug__ and sys.argv[1:] in (['--check'],['--write'])
    assert sha(OUT/BOARD)==read(E/'project.json')['readback']['board_hash']
    assert sha(M/BOARD)==LOCK
    result=board_fit(OUT/BOARD)
    existing=E/'assembly.json'
    replace=existing.exists() and sys.argv[1]=='--write'
    if replace:assert read(existing)['candidate']==result['candidate']
    receipt('assembly',result,sys.argv[1]=='--check',replace)
    print('fitting.py',len(result['interfaces']),'interfaces',result['isolation']['pairs'],'intercepted pad pairs',
          result['center_displacement']['0.25']['minimum'],'mm at opposing center shift')

