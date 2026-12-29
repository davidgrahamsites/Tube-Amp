"""Check that the old rectangular reserves actually contain the newer STEP extents."""
from cabinet import *
from shapely import union_all
def covers(bounds,rooms):
    # At each boundary, compare the complete XY rectangle with the union of the occupied slabs.
    x,y,z,a,b,h=bounds
    planes=sorted({z,h}|{v for t in rooms for v in (t[2],t[5])if z<v<h})
    want=rect(x,y,a,b)
    for s,e in zip(planes,planes[1:]):
        if e-s<1e-6:continue
        have=union_all([rect(i,j,k,l) for i,j,m,k,l,n in rooms if m<=s+1e-7 and n>=e-1e-7])
        if not have.buffer(.0001).covers(want):return False
    return True
def project_cases(plan,stock=False):
    result={}
    solids=load('clearance')['sets']
    if not stock:solids['power']['bodies'].update(load('power_case')['boxes'])
    old=load('stock')['components'] if stock else {}
    for name,group,dx,dy,dz in [('Power','power',0,0,0),('reverb','reverb',0,0,0),('T05','return',90,65,-9)]:
        board=plan['boards'][name]
        proj={}
        rooms=plan['pieces'][name]
        missing={}
        for key,item in solids[group]['bodies'].items():
            a,b,z,d,e,h=old.get(group+'/'+key,item)['bounds']
            projection=offset(transform(board['origin'],board['axes'],[a-dx,-e-dy,z,d-dx,-b-dy,h]),dz=dz)
            proj[key]=projection
            if not covers(projection,rooms):missing[key]=projection
        result[name]=dict(screened=len(proj),excess=missing,rooms=[list(b)for b in rooms],axes=board['axes'],origin=offset(board['origin']*2,dz=dz)[:3],
                          highest=max((v['bounds'][5],k)for k,v in solids[group]['bodies'].items()),
                          lowest=min((old.get(group+'/'+k,v)['bounds'][2],k)for k,v in solids[group]['bodies'].items()))
        if not stock:plan['pieces'][name]=rooms+list(missing.values())
    return result
def inspection():
    cfg=json.loads((COMPACT/'layout.json').read_text())
    plan=arrange(cfg,inputs())
    q=plan['pieces']
    q['Main'],study=bend_study(plan)
    q['T05']=[offset(b,dz=-9)for b in q['T05']]
    baseline=project_cases(plan,True)
    bodies=project_cases(plan,False)
    added,panel=panel_geometry(plan,cfg)
    q['controls']=q['controls']+added
    pairs=independent(plan)
    blade,mate=tongue()
    gaps={n:apart(blade,row)for n,row in q.items()if n not in ('Main','controls')}
    q['Main']+=blade
    driver=rotate(plan,cfg['speaker'])
    return dict(stock=baseline,installed=bodies,main=study,controls=panel,blade=minimum(gaps),driver=driver['hits'],
                pairs=len(pairs),lowest=minimum(pairs),fails={k:v for k,v in pairs.items()if v<5-1e-6},release=False)
if __name__=='__main__':
    data=inspection()
    for section in ('stock','installed'):
        print(section)
        for k,v in data[section].items():
            print(k,v['screened'],v['highest'],v['lowest'],len(v['excess']),str(v['excess'])[:236])
    print(data['lowest'],data['fails'],data['blade'],data['driver'])
    payload=json.dumps(data,indent=2,sort_keys=True)+'\n'
    path=DATA/'body_fit.json'
    if sys.argv[1:]==['--save']:path.write_text(payload)
    if '--probe'not in sys.argv:assert path.read_text()==payload
