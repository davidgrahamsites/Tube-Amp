"""Cut one PH plug through the web between two holes. Save geometry only. Keep viewing separate."""
from mating import get,E,prepare,shifted,V,bounds,digest
import json,sys
def loops(solid,x):
    paths=[]
    for piece in solid.Solids:
        if not piece.BoundBox.XMin<x<piece.BoundBox.XMax:continue
        paths_here=[]
        for wire in piece.slice(V(1,0,0),x):
            assert wire.isClosed()
            points=wire.discretize(Deflection=.002)
            pts=[[round(-p.y-18.75,5),round(p.z,5)]for p in points]
            assert pts[0]==pts[-1] and len(pts)>3
            paths_here.append(pts)
        if paths_here:paths.append(paths_here)
    return paths
def cut():
    k='JC031';q=get('poses')['rows'][k]
    a=get('mating')['rows'][k]
    header,housing,_=prepare()
    h=header('power',k);p=housing(q)
    w=q['origin'][0]
    assert w==307.8 and a['first']==1.87 and q['part']=='PH2'
    result={}
    for lift in (0,.65,a['first']):
        form=shifted(p,q['axes'][2],lift)
        hit=loops(h.common(form),w)
        view=loops(form,w)
        print('JC031 section at',lift,'body',len(view),'overlap',len(hit))
        assert bool(hit)==(lift<a['first'])
        assert len(hit)<=1 and view
        result[str(lift)]=dict(plug=view,common=hit)
    return dict(ref=k,header=loops(h,w),trials=result,plane_x_mm=w,origin_y_mm=18.75,unit='mm',
       inputs={k:digest(E/(k+'.json')) for k in ('poses','mating','models')},
       note='Plane through the guide rib, between the two contacts. Other heights and the floor interference are out of this section. This is a comparison of trial geometry. It has no physical sign-off.')
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--save'])
    file=E/'sections.json';t=json.dumps(cut(),sort_keys=True,indent=1)+'\n'
    if '--save'in sys.argv:file.write_text(t)
    assert file.read_text()==t
