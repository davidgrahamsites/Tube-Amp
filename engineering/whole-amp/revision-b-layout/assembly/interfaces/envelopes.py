"""First-pass mated body envelopes in each board frame. No service or insulation claim."""
from pathlib import Path
from itertools import combinations,product
from collections import Counter
import json, math, sys, hashlib
ROOT=Path(__file__).resolve().parents[1]
E=ROOT/'evidence'
FIT=ROOT.parent/'board-fit'
def get(name,at=E):return json.loads((at/(name+'.json')).read_bytes())
def items(br):return json.loads((E/(br+'.js')).read_text().split(',',1)[1].rstrip(');\n'))['design']['parts']
def bbox(p):
    x,y,z,u,v,w=p
    return [x,-v,z,u,-y,w]
def axis_rect(c,along,w,d,shift=0):
    x,y=c;u,v=along
    xy=[(x+a*u+b*v,y+a*v-b*u)for a,b in product((-w/2,w/2),(shift-d/2,shift+d/2))]
    return [min(t)for t in zip(*xy)]+[max(t)for t in zip(*xy)]
def six(rect,base,top):
    assert top>base,(rect,base,top)
    return [round(j,5) for j in [*rect[:2],base,*rect[2:],top]]
def span(a,b):
    return [round(min(v,z)-max(u,w),5)for u,v,w,z in zip(a,a[3:],b,b[3:])]
def measure(a,b):
    overlap=span(a,b)
    return round(-min(overlap) if min(overlap)>0 else math.hypot(*[max(0,-v)for v in overlap]),5)
def pose(k,p,h,part,axis_data,registered=False):
    ident=part['key']
    w,d,t=part['size']
    pt=[a[2:] for a in p['nets']if a[0].isdigit()]
    dx,dy=[round((b-a)/part['pitch'],4)for a,b in zip(*pt[:2])]
    mid=[sum(q)/len(q) for q in zip(*pt)]
    z=part['seated']
    via='Upright'
    margin=''
    if ident=='PC2':
        # Right angle. Use the earlier opening from the PCB drawing, with the full uninserted length.
        v=axis_data['pc']
        assert abs(v['opening_at_x']-h[0])<.08 and abs(mid[1]-24)<.001
        assert abs(v['body_xy'][2]-v['body_xy'][0]-t)<1e-6
        via='Full projection to the left'
        margin='Hold the engagement and height above the board. The box starts at board level. Remove J1106 first in the service study.'
        rect=v['body_xy']
        if registered:
            # The stock header has a slightly different opening from the planning drawing.
            rect=[h[0]-t,rect[1],h[0],rect[3]]
        return six(rect,0,d),via,margin
    assert abs(dx)+abs(dy)==1 and len(pt)==part['circuits'],(k,p['nets'])
    if ident=='PH3':
        assert k=='J902' and p['rear'] and dx==0 and dy==1
        # Rear pin to front edge is 6.25 mm. The rear wall is 1.35 mm behind the pins.
        x=h[0]+9.6
        via='Side entry on back'
        margin='The shell projects %.2f mm past the panel board. Check the bend, release and panel support.'%(x-260)
        low,top=h[2],-1.60
        if registered:
            center=-4.70+part['datums'][0][1]
            low,top=center-d/2,center+d/2
        return six([x-t,mid[1]-w/2,x,mid[1]+w/2],low,top),via,margin
    assert not p['rear']
    if ident.startswith(('GM','MS')):
        # 3.7 mm on the short side. The screw side runs 11.3 mm from the pin row.
        rect=axis_rect(mid,(dx,dy),w,d,3.8)
        if k in axis_data['screws']:
            q=axis_data['screws'][k]
            delta=[round(u-v,4)for u,v in zip(rect,q)]
            assert delta[:2]==delta[2:],(k,rect,q)
            axis_data['translation'][k]=delta[:2]
        margin='Check the seating depth and the offset to the screw face.'
        # The full-height part below the shoulder is nested inside its own header.
        # Start the full width at the lower of the header top and plug shoulder.
        # The MS5 case projects 0.1 mm lower than the GM family in this trial.
        nose=8.4 if registered and ident=='MS5'else 8.3
        shoulder=round(z-t+nose,5)
        return six(rect,min(h[5],shoulder),z),'Screw side offset',margin
    if ident=='MF4':
        spec=axis_data['upright']
        assert spec['header']['part']==p['mpn']and spec['plug']['part']==part['name']
        z=max(z,spec['header']['catalog_mated'])
        via='Vertical lock ramp'
        margin='Check the 17.56 mm drawing against the 17.64 mm catalog entry. P1 removes this plug.'
        rect=axis_rect(mid,(dx,dy),w,d,1.98)
    elif ident=='KK5':
        via='Unseated upper bound'
        margin='JR6 has no confirmed mating depth. Check the full loose housing above the header and confirm the lock position.'
        # The whole housing is raised as an upper bound. Screen from the board to that limit.
        rect=axis_rect(mid,(dx,dy),w,8.5)
        return six(rect,0,h[5]+t),via,margin
    else:
        # The cavity row does not always lie at the center of the housing.
        shift=-part['datums'][0][1] if registered else 0
        rect=axis_rect(mid,(dx,dy),w,d,shift)
        margin='Verify the cavity offset, latch and wire exit.' if registered else 'The trial centers the housing on the pin row. Verify the actual latch and wire exit.'
    return six(rect,z-t,z),via,margin
def solve():
    chassis=get('chassis')['parts']
    h=get('harness')['sites']
    power=get('power',FIT)
    data={'translation':{},'pc':power['j1109'],'screws':{k:u['box']for k,u in power['interfaces'].items() if 'box'in u},'upright':get('upright-inputs',FIT)}
    native=get('clearance')['sets'];panel=get('panel_fit')['bounds']
    revised=get('power_case')
    assert revised['input']==get('power_fit')['sha256']
    native['power']['bodies'].update(revised['boxes'])
    use={u:v for v in chassis.values()if 'seated'in v for u in v['uses']}
    assert set(use)==set(h['mates'])
    all_cases={};clashes=[];counts=Counter();fits={}
    for br in ('main','power','reverb','panel'):
        q=items(br)
        bodies={r:bbox(v)for r,v in panel.items()} if br=='panel' else {r:bbox(v['bounds'])for r,v in native[br]['bodies'].items()}
        pos={k:pose(k,q[k],bodies[k],use[k],data)for k in use if k in q}
        adjusted={k:pose(k,q[k],bodies[k],use[k],data,True) for k in pos}
        for k,(box,via,margin)in pos.items():
            seat,caption,notes=adjusted[k]
            first=sorted((measure(seat,v),r) for r,v in bodies.items()if k!=r)
            second=sorted((measure(seat,v[0]),r) for r,v in adjusted.items()if k!=r)
            gap=sorted((measure(box,v),r) for r,v in bodies.items()if k!=r)
            other=sorted((measure(box,v[0]),r) for r,v in pos.items()if k!=r)
            facts=dict(board=br,part=use[k]['key'],row=via,envelope=box,
                nearby=gap[:3],other=other[:1],bodies=[r for dist,r in gap if dist<0],
                plugs=[r for dist,r in other if dist<0],limit=margin)
            facts.update(registered=seat,registered_limit=notes,new_near=first[:3],new_other=second[:1],
                         new_bodies=[r for dist,r in first if dist<0],new_plugs=[r for dist,r in second if dist<0])
            all_cases[k]=facts
            if facts['bodies']or facts['plugs']:clashes.append(k)
            counts['body']+=len(gap)
        counts['pair']+=math.comb(len(pos),2)
    assert len(all_cases)==58
    assert all_cases['J1112']['nearby'][0]==(1.37,'Q201')
    blocks=get('fixture')['trials']
    for option,design in blocks.items():
        possible=set(h['stages'][option]); room={}
        for k,a in design['positions'].items():
            area=six(a['xy'],a['base'],a['base']+get('witness')['blocks']['J1008']['bounds'][5])
            tests=sorted((measure(area,v['envelope']),t) for t,v in all_cases.items()if t in possible and v['board']==all_cases[k]['board'])
            new_tests=sorted((measure(area,v['registered']),t) for t,v in all_cases.items()if t in possible and v['board']==all_cases[k]['board'])
            room[k]=dict(nearest=tests[0],registered=new_tests[0],new_flags=[r for g,r in new_tests if g<0],tested=len(tests),overlap=[r for g,r in tests if g<0],body=area)
        fits[option]=room
    paths=[E/(k+'.json')for k in ('chassis','clearance','harness','panel_fit','witness','fixture','power_case','power_fit')]+[FIT/(s+'.json')for s in ('power','upright-inputs')]
    changed=sorted(k for k,v in all_cases.items()if v['new_bodies'] or v['new_plugs'])
    return dict(registered_flags=changed,earlier_power_offset=data['translation'],sites=all_cases,flags=sorted(clashes),counts=counts,fixtures=fits,unit='mm',
                explanation='Axis-aligned boxes only. A negative value means a common box volume. Test the actual solids before declaring a collision. Keep withdrawal, insulation, cable bends and heat open.',
                sources={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in paths},physical=False,release=False)
if __name__=='__main__':
    assert __debug__
    data=solve()
    print(len(data['sites']),data['counts'])
    print('Registered flags',data['registered_flags'])
    for k in data['flags']:
        q=data['sites'][k];print(k,q['bodies'],q['plugs'],q['nearby'][0])
    for stage,r in data['fixtures'].items():print(stage,len(r),[(k,v['overlap'])for k,v in r.items()if v['overlap']])
    path=E/'plug_space.json';text=json.dumps(data,indent=1,sort_keys=True)+'\n'
    if sys.argv[1:]==['--save']:path.write_text(text)
    assert path.read_text()==text
