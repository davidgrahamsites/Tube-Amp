"""Bind the shifted power device to the current drill and clearance study. Board units are mm."""
from itertools import combinations
from pathlib import Path
import json,math,sys,copy
import spacing
from references import OUT,digest
from registry import REVIEW

def read(name):
    return json.loads((OUT/(name+'.json')).read_text())
def axial(a,b):
    return [max(y-u,x-v)for x,y,u,v in zip(a,b,a[3:],b[3:])]
def gap(a,b):
    return round(math.hypot(*[max(x,0)for x in axial(a,b)]),5)
def layout():
    q=read('power_fit');shift=q['placement']
    assert digest(REVIEW/q['board'])==q['sha256']
    p=read('native')['boards']['power']['parts']
    dx=shift['dx'];v=p['Q201']
    assert v['xy']==shift['original'] and v['angle']==-90
    moved=copy.deepcopy(v)
    moved['xy']=shift['trial']
    moved['yard']=[round(i+dx,6) if k%2==0 else i for k,i in enumerate(v['yard'])]
    for pad in moved['pads']:
        pad['xy'][0]=round(pad['xy'][0]+dx,6)
        pad['drill']=[q['selected']]*2
    bodies=read('clearance')['sets']['power']['bodies']
    old=bodies['Q201']['bounds']
    shape=bodies['Q201']
    shape['bounds']=spacing.update(old,dx)
    for r in q['refs']:
        g=bodies[r]
        assert len(g['leads'])==3
        for lead in g['leads']:
            assert lead[-2]=='diameter_gap_mm'
            lead[-1]=round(lead[-1]+q['selected']-q['baseline'],5)
            assert lead[-1]>0
    clashes=[];near=[];pairs=0
    for a,b in combinations(bodies,2):
        c=bodies[a]['bounds'];d=bodies[b]['bounds'];pairs+=1
        if max(axial(c,d))<0:clashes.append([a,b])
        if 'Q201'in (a,b):near.append([gap(c,d),b if a=='Q201'else a])
    assert not clashes and pairs==21736,(pairs,clashes)
    assert math.isclose(gap(shape['bounds'],bodies['J1112']['bounds']),shift['new_gap'])
    assert math.isclose(gap(old,bodies['J1112']['bounds']),shift['original_gap'])
    # Q201.3 is an oval. On the rotated part its long direction is X.
    pad=moved['pads'][2];assert pad['shape']==2 and pad['size']==[1.905,2.0]
    radius=1.905/2
    projected=radius+(1-radius)/math.sqrt(2)
    space={t:shift[t]-(projected+qwidth/2) for t,qwidth in [('old_trace_axis',.8),('shifted_trace_axis',.8),('revised_trace_axis',.8)]}
    assert space['shifted_trace_axis']<0<space['old_trace_axis']<space['revised_trace_axis']
    return dict(input=q['sha256'],units='mm',changed_part=moved,boxes={k:bodies[k] for k in q['refs']},neighbors=sorted(near)[:8],
                pads=space,pairs=pairs,common=clashes,proof='B1 model translated with Q201. Pin sections stay centered on the local hole axes. The drill trial changes all nine hole diameters. No thermal or installation validation.',
                physical=False,release=False)
if __name__=='__main__':
    assert __debug__
    data=layout();file=OUT/'power_case.json';s=json.dumps(data,sort_keys=True,indent=1)+'\n'
    if '--save'in sys.argv:file.write_text(s)
    assert file.read_text()==s
    print(data['pairs'],data['neighbors'][:4],data['pads'])
