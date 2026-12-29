"""Fit the two local branch covers. Preserve one termination per fitted contact."""
from geometry import gap,inside,transform
from surfaces import inputs

# All three positions stay in the Power board frame. Use the entire outer
# rectangle for neighboring wire tests. Remove material only over Q201.
COVER12=[342.50,10.15,339.725,351.10,21.65,346.725]
COVER15=[333.,27.,346.725,356.,45.,355.5]


CUT=[[333.,27.,346.725,356.,37.6,355.5],[338.25,37.6,346.725,356.,45.,355.5]]


def under_covers(plan,power):
    board=plan['boards']['Power']
    def envelope(k,height):
        a,b,c,d=power[k]['yard']
        return transform(board['origin'],board['axes'],[a,b,0,c,d,height])
    q=envelope('Q201',18.95)
    assert power['Q201']['part'].endswith('TO-220-3_Vertical')
    original=gap(q,COVER15)
    final=min(gap(q,b)for b in CUT)
    assert 0<original<5<final
    # Keep room for a raised axial resistor. The 5 mm standoff is a trial,
    # not a manufacturer minimum or proof of temperature rise.
    assert power['R801']['part'].endswith('AC03_P22')
    r=envelope('R801',4.8+5.)
    space=min(gap(r,b)for b in CUT)
    assert space>=12.
    assert all(inside(v,COVER15)for v in CUT)
    # Retain a feed opening above J1102. The front corner now stops at Y=37.6.
    throat=[338.5,37.,346.725,344.,42.,346.725]
    j=board['ports']['J1102']
    assert inside(throat,j[:5]+[346.725])
    assert all(inside(throat[:1]+[37.6]+throat[2:4]+[37.6]+throat[5:],b) for b in CUT)
    return dict(outline=CUT,entry=throat,prior_Q201=original,Q201=final,R801=space,
          support_height_verified=False,thermal_verified=False)


def neighbors(plan,key,box,power):
    ports=plan['boards']['Power']['ports']
    beside=min((gap(box,b),k) for k,b in ports.items()if k!=key)
    other=min((gap(box,b),k) for k,q in plan['pieces'].items()
              if k not in ('Power','split')for b in q)
    assert beside[0]>=5. and other[0]>=7.
    tip=ports[key]
    # The connector record includes an extra 9 mm turn above the seated plug.
    assert abs(tip[5]-9-334.525)<1e-7
    assert inside([tip[0],tip[1],box[2],tip[3],tip[4],box[2]],box)
    h=box[2]-324.725
    under=[]
    for ref,x in power.items():
        if ref==key or not x['yard']:continue
        a,b,c,d=x['yard']
        bounds=[a+6,b+8,box[2],c+6,d+8,box[5]]
        if gap(box,bounds)<1.:
            under.append(ref)
    # Inspect actual height and temperature. Do not infer height from the courtyard.
    return dict(body=box,header=beside,assembly=other,nearby=sorted(under),
                gate_height_mm=round(h-5.,3),above_plug=round(box[2]-334.525,3))


def check(plan,table):
    parts=inputs()['parts']['power']['parts']
    assert plan['pieces']['split']==[COVER15]
    assert gap(COVER12,COVER15)>=5.
    low=neighbors(plan,'J1101',COVER12,parts)
    high=neighbors(plan,'J1102',COVER15,parts)
    index={r['key']:r for r in table}
    for k,pins in [('coil',[1,2]),('rcoil',[1,3]),('mrail',[1,2,3]),('rrail',[1,2,3]),
                   ('t05drv',[1,2])]:
        r=index[k]
        s=r['sides'][int(k=='t05drv')]
        first=k in ('coil','rcoil')
        assert s['port']==('J1101' if first else 'J1102') and s['pins']==pins
        box=COVER12 if first else COVER15
        for j,c in enumerate(s['point']):
            if j!=s['axis']:
                assert box[j]+r['r']<=c+1e-6<=box[j+3]-r['r']+2e-6,(k,j,c,r['r'])
        if not first:
            # The right wall is continuous across both rectangles. Apply
            # the notch to the left wall and to the Y=45 exit.
            window={'t05drv':CUT[0],'mrail':CUT[1],'rrail':COVER15}[k]
            assert (s['axis'],s['side'])=={'t05drv':(0,-1),'mrail':(1,1),'rrail':(0,1)}[k]
            assert all(window[j]+r['r']-1.e-6<=c<=window[j+3]-r['r']+1.e-6
                 for j,c in enumerate(s['point']) if j!=s['axis']),(k,s)
    return dict(notch=under_covers(plan,parts),J1101=low,J1102=high,covers_gap=gap(COVER12,COVER15),
         live_parts_checked=False,crimps=False,supports=False)
