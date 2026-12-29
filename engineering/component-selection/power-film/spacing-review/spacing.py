"""Read the two Power drawings. Check bodies, mating envelopes and pitched-lead limits only."""
import json,sys,re
from pathlib import Path
from math import hypot
from shapely.geometry import box
D=Path(__file__).resolve().parent
F=D.parent
C=F.parent
W=C.parent/'whole-amp'
L=W/'revision-b-layout'
Q=L/'board-fit'
sys.path.insert(0,str(Q))
import native as n
B='power/PowerControl_B.kicad_pcb'
OLD=L/'power-fit-review'/B
NEW=L/'mated-review'/B
SP=L/'power-fit/evidence/spacing.json'
MECH=SP.with_name('mechanical.json')
ID=L/'installed-heat/evidence/revised.json'
PAN=F/'panasonic-contract.json'
FAR=F/'faratronic-contract.json'
CRC=C/'fc6136-fit-contract.json'
BUY=C/'current-build/power-rail-filter-parts.json'
SRC=D/'sources.json'
V=L/'fit/vent/evidence/checks.json'
OUT=D/'evidence.json'
INPUTS=[OLD,NEW,MECH,SP,ID,PAN,FAR,CRC,BUY,V,SRC,n.TRIAL,n.SHELL,n.FILM,
 F/'evidence/Panasonic-EZPV-R9.pdf',C/'evidence/CRC-FC6136.pdf',Q/'native.py',Path(__file__).resolve()]
NAMES=['C12','C13','C25','C26']
CHAIN=['R552','R551','R550']
def r(x):return round(x,6)
def rect(x,y,w,h):return box(x-w/2,y-h/2,x+w/2,y+h/2)
def bounds(frame):return [r(i)for i in frame.bounds]

def geometry():
    old=n.read(SP);m=n.read(MECH);installed=n.read(ID)
    assert old['candidate']==m['candidate']==n.sha(OLD)
    assert installed['boards']['power']['board_hash']==n.sha(NEW)
    assert not old['release']and not m['hardware_verified']
    raw=NEW.read_text();p=n.footprints(raw)
    assert p==n.footprints(OLD.read_text())
    for text in re.findall(r'\n\t\(footprint .+?\n\t\)',raw,re.S):
        if 'Panasonic_EZPV60506MTC'not in text:continue
        h=n.parse(text);ref=next(s[2]for s in n.children(h,'property')if s[1]=='Reference')
        assert ref in NAMES
        pads=list(n.children(h,'pad'))
        sets={k:sorted(n.point(z,'at')for z in pads if z[1]==k)for k in ['1','2']}
        assert sets=={'1':[(0.,0.),(0.,10.2)],'2':[(52.5,0.),(52.5,10.2)]}
        assert all(n.point(z,'size')==(4.,4.)and float(n.child(z,'drill')[1])==1.8 for z in pads)
    parts={k:box(*v['body'])for k,v in p.items()if v['body']}
    for k,v in m['phoenix'].items():parts[k]=parts[k].union(box(*v['continuous_sweep']))
    for k,v in m['jst'].items():parts[k]=parts[k].union(box(*v['projection']))
    for key in ['body_xy','full_wire_xy']:parts['J1109']=parts['J1109'].union(box(*m['J1109'][key]))
    for k,d in old['below_guideline'].items():
        for z,v in d.items():
            assert abs(parts[k].distance(parts[z])-min(u for u in v['current'].values()if u!=None))<1e-6
    return p,parts

def proposal(p,b,x=14.65):
    """Leave all neighbors fixed except the three backup bodies. Flag plugs that have to move."""
    layout=b.copy()
    for k,a,d in zip(CHAIN,[14.42,28.07,45.90],[25.85,43.31,61.14]):
        z=p[k]['body'];layout[k]=rect(x,(a+d)/2,z[3]-z[1],z[2]-z[0])
    for k,u,v in zip(NAMES,[55.06,55.06,123.18,123.18],[14.25,50.75,14.25,50.75]):
        layout[k]=rect(u,v,58,26)
    conflict={};remain={}
    for k in NAMES:
        distances=sorted((r(layout[k].distance(z)),j)for j,z in layout.items()if k!=j)
        conflict[k]={j:g for g,j in distances if g<10}
        remain[k]=[list(pair)for pair in distances if 10<=pair[0]<12]
    width=p['R552']['yard'][3]-p['R552']['yard'][1]
    return dict(x=x,courtyard_gap=r(x-width/2-p['R17']['yard'][2]),
        R17_2_to_R552_1=r(hypot(x-6.90,25.85-17.78)-2.1),
        H1_staff_to_R552_2=r(hypot(x-4.99873,14.42-5)-3.45-.9),
        last_case_to_J1106=r(layout['C26'].distance(layout['J1106'])),
        boxes={k:bounds(layout[k])for k in NAMES+CHAIN},unmoved_obstacles=conflict,
        other_nearby=remain,front_copper=r(14.25-5.1-2),rear_plug_projection_gap=r(78.2-4.2-50.75-13))

def fit(s,pan,bank,setup):
    b=s['CDE'];c=n.read(CRC);f=n.read(FAR)
    models=[(pan['mpn'],[58,26,41],pan['pitch_nominal_mm'],[1,1],1.4,2,600,1,105),
      (b['id'],[v+b['body_pm']for v in b['nominal_LWH']],b['grid'],b['pitch_pm'],b['diameter']+b['diameter_pm'],4.5,600,1.25,125),
      (f['mpn'],[43,36,47],f['pitch_mm'],f['pitch_tolerance_mm'],1.25,3.3,600,1.35,105),
      (c['mpn'],[58.5,36,51],c['pitch_nominal_mm'],[1,.5],None,3,900,None,None)]
    assert bank['nominal_each_uF']==50 and pan['body_nominal_L_W_H_mm']==[57,25,40]
    test=bank['cold_unloaded_CB482'][0]['B_SCREEN_before_cutoff_closed_V']
    under=setup['thickness']+setup['tail_below_board']+setup['power'][2]
    below=setup['main'][2]-under
    assert r(below)==n.read(MECH)['power_to_tails']
    out={}
    for k,size,grid,tol,d,l,voltage,slope,limit in models:
        nominal=hypot(grid[0]-52.5,grid[1]-10.2)
        same=nominal<1e-6
        need=d+hypot(*tol)if same else None
        v105=voltage*(1-.01*slope*20)if slope else None
        out[k]=dict(max_LWH=size,nominal_grid=grid,same_grid=same,
            min_ideal_hole_for_rectangular_pitch_corner=r(need)if need else None,
            rigid_miss_at_1_8=r(need-1.8)if need else None,
            remaining_min_lead=r(l-setup['thickness']),vertical_margin=r(below-size[2]-setup['required_vertical_trial']),
            min_main_z=r(size[2]+under+setup['required_vertical_trial']),
            V_105=r(v105)if slope else None,
            margin_to_cold_CB482_at_105=r(v105-test)if slope else None,
            crossing_C=r(85+100*(1-test/voltage)/slope)if slope else None,
            upper_C=limit)
    return out

def main():
    p,b=geometry()
    cfg=n.read(n.TRIAL);st=n.read(n.SHELL)
    gap=b['JP024'].bounds[0]-b['R17'].bounds[2]
    cover=n.read(n.FILM)['cabinet']['user_measurements']['upper_cover_installed_AB']['distance_mm']
    speaker=n.read(V)['cabinet_examples']['depth_to_magnet_example']
    bank=n.read(BUY)['capacitor_bank']
    a=proposal(p,b);z=proposal(p,b,13.65)
    assert z['courtyard_gap']==-.9 and a['courtyard_gap']==.1
    assert set().union(*(d.keys()for d in a['unmoved_obstacles'].values()))=={'JP024','JP025','J1105','J1111'}
    assert a['last_case_to_J1106']==10.12 and a['rear_plug_projection_gap']==10.25
    cases=fit(n.read(SRC),n.read(PAN),bank,cfg)
    assert cases['EZPV60506MTC']['vertical_margin']==.7 and cases['BLS506K601R304']['vertical_margin']==-4.3
    assert st['outer_xyz'][:2]==[440,130] and cover==155
    return dict(units='mm, V, degrees Celsius. Positive gap clears the named limit.',
       source_sha256={str(k.relative_to(C.parent)):n.sha(k)for k in INPUTS},
       corridor=r(gap),best_single_row=r((gap-4*26)/5),single_row_deficit=r(154-gap),
       unchanged={k:bounds(b[k])for k in NAMES},changed_projection=a,
       rejected_x_13_65={k:z[k]for k in ('courtyard_gap','H1_staff_to_R552_2','R17_2_to_R552_1')},
       parts=cases,cover={str(d):dict(depth_balance=cover-d,speaker_same_depth_deficit=r(speaker+d-cover))for d in (130,145,156)},
       hardware_verified=False,operation_authorized=False,release=False)
if __name__=='__main__':
    if not __debug__ or sys.argv[1:]not in ([],['--write']):raise SystemExit('Use spacing.py [--write]')
    data=main()
    if '--write'in sys.argv:OUT.write_text(json.dumps(data,indent=1,sort_keys=True,allow_nan=False)+'\n')
    assert n.read(OUT)==data
    print('spacing.py',data['best_single_row'],data['changed_projection']['other_nearby'],data['changed_projection']['unmoved_obstacles'])
