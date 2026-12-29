"""Test the power studies in the reference cabinet. Write only the assembly comparison."""
from copy import deepcopy
from schedule import DATA,PRESENT,PRODUCT,DRAW
import sys,json
sys.path.insert(0,str(PRESENT))
from sources import read,digest,inputs,FILES
from assembly import arrange,independent,rotate
from geometry import spans,inside,gap
from service import order
import component_fit,power_bay,top_checks,raceways,bonds,heater_run,mounts,panel_clearance,charge_fit,fuses

PLACES=('S51','S52','S53','S54')
def bodies():
    docs=read(DATA/'chassis.json')['parts']
    for key in ['HSA','IRM','MGJ','F215']:
        assert docs[key]['sha256']==digest(PRODUCT/docs[key]['step'])
    assert docs['HSA']['mount_check']['verified']==2
    assert docs['F215']['end_check']['verified']==2
    assert docs['MGJ']['pin_check']['verified']==5 and docs['IRM']['pin_check']['verified']==4
    return docs

def compare(origin,cfg,margin,shifts):
    plan=deepcopy(origin)
    changes={}
    for key in PLACES:
        box=plan['boxes'][key]
        axis=2 if key in PLACES[:2] else 0
        move=0 if not shifts or key=='S51'else (-margin if key=='S54'else margin)
        box[axis]+=move-margin
        box[axis+3]+=move+margin
        plan['pieces'][key]=[box]
        assert spans(box)[axis]==30+2*margin
        changes[key]=dict(reservation=box,axis='XYZ'[axis],shift=move)
    bounds=independent(plan)
    sp=rotate(plan,cfg['speaker'])
    paths=order(plan,cfg,sp['terminal_bound'])
    failed={tag:value for tag,value in bounds.items() if value<5-1e-7}
    specific={k:round(v,5) for k,v in bounds.items() if 'S5'in k and v<=7}
    audit=dict(edge_mm=margin,shifts=shifts,boxes=changes,minimum=min(bounds.values()),checks=len(bounds),
               reduced=failed,near=specific,speaker_checks=sp['count'],speaker_hits=sp['hits'],
               blocked=sorted(paths['blocked']),pass_geometry=not(failed or sp['hits']or paths['blocked']))
    return audit,plan,paths,sp['terminal_bound']

def field(plan,cfg,data,paths,terminal):
    # The current geometry check uses bare assembly removal after detaching the wiring.
    assert not paths['blocked'] and paths['paths']==70 and paths['cross_checks']==2415
    routes=read(PRESENT/'trunks.json')
    checked={
        'Body allowances':component_fit.check(plan,data),'Top panel':top_checks.check(plan,cfg,data),
        'Charge':charge_fit.check(plan),'Board axes':mounts.check(plan,data),'Inlet':fuses.check(plan),
        'Control face':panel_clearance.face(plan,cfg),'LRS':power_bay.check(cfg,plan,data,paths),
        'Two supply corridors':raceways.check(cfg,plan,terminal,routes),
        'Bonding routes':bonds.check(cfg,plan,terminal,routes),
        'Heater route':heater_run.check(plan,cfg,terminal,routes)}
    shifts=checked['Body allowances']['body']['parts']
    for k in PLACES:assert sorted(spans(shifts[k]['block']))==[17,30,72.5]
    return dict(checks=list(checked),shell=plan['size'],paths=paths['paths'],pairs=paths['cross_checks'],
                includes_wiring=paths['includes_wiring'],component={k:shifts[k]for k in PLACES})

def seat_check(area,seat,parts,reference):
    offset=round(area[2]+seat-parts['IRM'][2],5)
    block=[round(v+offset if n in (2,5)else v,5)for n,v in enumerate(reference)]
    lows=round(block[2]-area[2],5)
    head=round(area[5]-block[5],5)
    assert inside(block,area)==(min(lows,head)>=0)
    sides={tag:round(gap(block,v),4)for tag,v in parts.items()if tag!='IRM'}
    return dict(seat=seat,below=lows,above=head,minimum=min(lows,head),block=block,
                neighbors=sides,inside=inside(block,area))

def pilots(plan,cases,cab):
    sample=component_fit.pilots(plan)
    assert sample==cab['components']['pilots']
    size=cases['IRM']['upper']
    assert size==[46.2,25.9,26.5]and cases['IRM']['nominal']==sample['IRM_nominal']
    assert cases['F215']['upper']==[20.5,5.3,5.3] and cases['MGJ']['upper']==[19.65,10.05,17.25]
    # Test the actual body and pin span, allowing 4.5 mm below the established seating face.
    rows={}
    for k,parts in sample['positions'].items():
        area=plan['boxes'][k]
        seat=parts['IRM'][2]
        amid=spans(parts['IRM'])
        assert [round(t,2)for t in sorted(amid)]==[22.5,26.4,46.7]
        upper=size[:2]if k=='B'else size[1::-1]
        mid=[(a+b)*.5 for a,b in zip(parts['IRM'][:2],parts['IRM'][3:5])]
        block=[p-d*.5 for p,d in zip(mid,upper)]+[seat-4.5]+[p+d*.5 for p,d in zip(mid,upper)]+[seat+22]
        assert inside(block,area)
        assert not inside(block,parts['IRM'])
        nearby={other:round(gap(block,obj),4)for other,obj in parts.items()if other!='IRM'}
        rows[k]=dict(box=area,seat=seat,block=[round(t,5)for t in block],lowest=block[2]-area[2],
                    above=area[5]-block[5],to_other=nearby)
        tests=[seat_check(area,z,parts,block)for z in [4,6,10,11.25,11.6,12,18.5]]
        assert [x['inside']for x in tests]==[False,True,True,True,True,True,False]
        assert max(v['minimum']for v in tests)==6.75
        assert tests[4]['below']==7.1 and tests[4]['above']==6.4
        assert all(min(x['neighbors'].values())>=7.85 for x in tests)
        rows[k].update(tests=tests,trial_index=4)
        assert rows[k]['lowest']==1.5 and rows[k]['above']==12 and min(nearby.values())>=6
    return dict(rows=rows,fuse=cases['F215']['upper'],bias=cases['MGJ']['upper'],
           cartridge_only=True,bias_placed=False,heat_W=sample['heat_bound_W'],min_support_gap=sample['gap'],
           pin_below_mm=4.5,case_above_mm=22,current_seat_mm=6,upper=size,old_case_reserve_mm=22.5,
           support_trial_mm=10,balanced_seat_mm=11.25,min_lead_mm=2.5,board_trial_mm=1.6,shortest_tail_mm=round(2.5-1.6,2))
def solve():
    docs=bodies()
    cfg=read(PRESENT/'layout.json')
    data=inputs();plan=arrange(cfg,data)
    fixed=read(PRESENT/'evidence/fit.json')
    assert all(fixed['source'][k]==digest(p) for k,p in FILES.items())
    assert cfg['gap']==5 and cfg['placement_allowance']==1
    assert fixed['design']['layout.json']==digest(PRESENT/'layout.json')
    assert fixed['design']['trunks.json']==digest(PRESENT/'trunks.json')
    studies=[compare(plan,cfg,n,shift) for n,shift in
             [(0,False),(.5,False),(1,False),(.5,True),(1,True),(1.25,True)]]
    assert [q[0]['pass_geometry']for q in studies]==[True,False,False,True,True,False]
    case,trial,paths,end=studies[4]
    assert all(v[0]['checks']==fixed['checks']and v[0]['speaker_checks']==fixed['speaker']['count']for v in studies)
    assert case['minimum']==5 and not case['speaker_hits']
    placement=field(trial,cfg,data,paths,end)
    assert all(sorted(i['margin'])==[2,3,9.5] for i in placement['component'].values())
    assert docs['HSA']['upper']==[72.5,30,17]
    files=[DATA/'chassis.json',DRAW/'receipts.json',PRESENT/'layout.json',PRESENT/'trunks.json',PRESENT/'evidence/fit.json']
    return dict(inputs={k.name:digest(k)for k in files},units='mm',cabinet_gap=cfg['gap'],placement=cfg['placement_allowance'],
            screen=dict(cases=[row[0]for row in studies],preferred=4,check=placement,
                        shift_plate_trial_mm=2.,interface_trial_mm=.3,normal_room=round(20-17-2-.3,3),
                        terminal_room_each=round((82-72.5)/2,3)),
            pilot=pilots(plan,docs,fixed),wiring_accepted=False,verified_physical=False,production=False,
            scope='Unwired B1 space study. Cabinet holds remain. Extra space does not allocate cables, terminal covers, a heat sink, additional parts or a released service operation.')
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--save'])
    result=solve()
    out=DATA/'power_space.json'
    raw=json.dumps(result,indent=1,sort_keys=True,ensure_ascii=False)+'\n'
    if '--save'in sys.argv:out.write_text(raw)
    assert out.read_text()==raw
    print('Space cases',[(x['edge_mm'],x['shifts'],len(x['reduced']))for x in result['screen']['cases']])
    print('Volumetric checks',result['screen']['check']['checks'],[row['tests'][row['trial_index']]['minimum']for row in result['pilot']['rows'].values()])
