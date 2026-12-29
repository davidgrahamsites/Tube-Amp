"""Rebuild the access screen from signed boards and compare it with the local receipt."""
import json,sys
from hashlib import sha256
from shapely.geometry import box
import native as n
import lid,lane,draw
from study import tidy


def inspect():
    c=lid.inputs()
    m=lid.summary(c)
    m['body_cases']=lid.body_hits(c,m)
    m['rear_mirror_placements']=lid.mirror(c)
    m['route'],lines=lane.screen(c,m,.08)
    fine,_=lane.screen(c,m,.04)
    assert abs(m['route']['min_surface_gap_bound'][0]-fine['min_surface_gap_bound'][0])<.055
    assert abs(m['route']['projected_minimum'][0]-fine['projected_minimum'][0])<.001
    m['route']['check_at_half_step']=dict(sample=fine['step'],clearance=fine['min_surface_gap_bound'],
               side=min(v['side'][0]for v in fine['rows'].values()))
    m['route']['clear_to_openings_only']=True
    m['measurements']=c['defs']
    m['release']=m['hardware_verified']=m['operation_authorized']=False
    m['counts']={k:len(m[k])for k in ('gmstb','microfit','xh')}
    m['board_hashes']={k:c[k]['hash']for k in ('main','reverb','power')}
    m['files']={str(p.relative_to(n.W.parent)):n.sha(p)for p in [
              n.NATIVE,n.ENTRY,n.TRIAL,n.SHELL,lid.HARNESS,lid.MICRO,lid.BASE,lid.SOCKET,n.PARTS,
              lid.R/'harness/families.py',n.C/'candidate-register.csv',lid.R/'main.html',
              *[n.D/(f+'.py')for f in ('native','orient','draw','lid','lane','service')]]}
    return tidy(m),lines,c


def drawing(m,lines,c):
    g=c['base']['tray']
    s=draw.Sheet('Main connector projections and the rear wire passage',
          'All 25 Main interfaces. The four stacked conductors reach a comparison station at X 325. The plugs on top still exceed the lid.',
          (-13,-28,468,187),1638)
    s.txt(0,-17,'03    /    MAIN CONNECTORS AND REAR PASSAGE',draw.WHITE,6.1,bold=1)
    s.txt(440,-17,'TRAY PLAN     ·     mm     ·     REVIEW ONLY',draw.LIT,4.25,'end',1)
    s.txt(0,-6,'Front wall      /      eight Micro-Fit housings project through the wall',draw.LIT,4.5)
    s.rect(0,0,440,130,draw.WHITE,draw.TRAY,.55)
    s.path(g['inside'],draw.LIT,.32)
    s.path(g['boards']['main']['tray_outline'],draw.MAIN,.57)
    s.rect(*g['pocket'],draw.RED,'#40202b',.36)
    s.txt(220,124,'REAR RECESS',draw.RED,4.6,'middle',1)
    for key,b in g['blocks'].items():
        s.rect(*b,draw.LINE,draw.FILL,.37)
        s.txt((b[0]+b[2])/2,120,key,draw.LIT,4.2,'middle',1)
    for k,t in c['main']['parts'].items():
        if not t['yard']or k in m['gmstb']:continue
        x,y,a,b=tuple(v+offset for v,offset in zip(t['yard'],(30.5,3.25)*2))
        s.rect(x,y,a,b,draw.LINE,draw.FILL,.22)
        if k in m['microfit']:
            s.rect((x+a)/2-3.425,m['microfit'][k]['housing_end_y'],(x+a)/2+3.425,y+.5,draw.RED,'#673649',.3)
        if k in m['xh']:s.rect(x,y,a,b,draw.MAIN,draw.FILL,.3)
    for j,q in m['gmstb'].items():
        x,y,a,b=q['xy_tray']
        s.rect(x,y,a,b,draw.POWER,'#4a2b23',.32)
        label=j if j.startswith('JM')else j[1:]
        s.txt((x+a)/2,(y+b)/2+1.22,label,draw.POWER,3.55,'middle',1)
    for row in m['overlaps'].values():s.rect(*row['box'],draw.RED,draw.RED,.2)
    for k in ('JR1','JR5'):
        x,y,a,b=m['side']['3.9']['plugs'][k]['full_xy']
        s.rect(x,y,a,b,draw.VIOLET,'#3c2b63',.4)
        s.txt(x-1.5,(y+b)/2+1.3,k,draw.VIOLET,3.7,'end',1)
    for coords in lines.values():
        path=[(float(x),float(y))for x,y,_ in coords[::18]]
        path.append((325.,104.))
        s.path(path,draw.VIOLET,1.9)
    s.circle(325.,104.,2.3,draw.WHITE,draw.VIOLET,.6)
    s.path([(327,104),(344,113),(361,113)],draw.WHITE,.38)
    s.txt(362,114.3,'End of wire check',draw.WHITE,3.7,bold=1)
    s.txt(0,141,'Violet    /    Four wires at separate heights to X 325, Y 104',draw.VIOLET,4.35,bold=1)
    s.txt(0,150,'These wires stop short of the Main terminals.',draw.WHITE,4.2)
    s.txt(232,141,'Amber    /    13 GMSTB plug boxes above Main',draw.POWER,4.35,bold=1)
    s.txt(232,150,'All 13 exceed the 85 mm tray lid. Cyan marks the four XH headers.',draw.LIT,4.15)
    return s.result()


def verify(m):
    assert m['counts']=={'gmstb':13,'microfit':8,'xh':4}
    assert m['overlaps']=={'JM901 / JM907':dict(area=8.028,box=[330.7,69.635,334.3,71.865])}
    assert m['stacks']['margin']==-3.30
    assert all(v['inside_margin']==-3.735 for v in m['microfit'].values())
    assert m['side']['7.7']['plugs']['JR1']['to_roof']==-2.
    assert m['side']['3.9']['plugs']['JR1']['z']==[66.2,81.2]
    assert m['side']['3.9']['plugs']['JR3']['floor']==2.05
    assert m['route']['minimum_lane_radius']>=6.17
    assert m['route']['min_surface_gap_bound'][0]>.45
    assert m['body_cases']['J1001']['C5']['mouth_remaining']==-5.
    assert m['body_cases']['J1002']['C8']['mouth_remaining']==-1.6
    assert m['body_cases']['J1004']['C20']['mouth_remaining']==0.
    assert not any(m[k]for k in ('release','operation_authorized','hardware_verified'))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertion checks.')
    assert sys.argv[1:]in ([],['--write'])
    m,lines,c=inspect()
    verify(m)
    for key,p in [('lid.json',json.dumps(m,ensure_ascii=False,indent=1)+'\n'),('lane.svg',drawing(m,lines,c))]:
        target=n.D/key
        if sys.argv[1:]:target.write_text(p)
        assert target.read_text()==p
        print(key,len(p),sha256(p.encode()).hexdigest()[:16])
