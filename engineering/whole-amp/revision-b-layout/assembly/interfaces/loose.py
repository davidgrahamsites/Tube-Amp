"""Study how to move the already-unplugged J1109 body out of the board view."""
from travel import swept,compare
from envelopes import get,E,bbox
import sys,hashlib,json
def loose_body():
    earlier=get('withdrawal')
    assert earlier['counts']=={'clear':15,'overlap':2}
    assert sorted(k for k,v in earlier['rows'].items() if v['status']!='clear')==['J1109/parts/J1106','J1109/plugs/J1106']
    assert earlier['J1109']['plugs']['8.9']==[0,0] and earlier['J1109']['plugs']['9'][1]>0
    poses=get('poses')['rows'];m=get('mating')['rows'];key=get('plug_space')['fixtures']
    board='power';ref='J1109';right='J1106'
    start=bbox(m[ref]['display_box'])
    parts=get('clearance')['sets'][board]['bodies']
    parts.update(get('power_case')['boxes'])
    objects=dict(parts={k:bbox(q['bounds'])for k,q in parts.items()if k!=ref},
                 plugs={k:bbox(q['display_box'])for k,q in m.items()if poses[k]['board']==board and k!=ref})
    for stage,group in key.items():
        objects[stage]={k:v['body']for k,v in group.items()if poses[k]['board']==board}
    def measure(box):
        return {k:compare(box,v)for k,v in objects.items()}
    tall=max(q[5]for q in [*objects['plugs'].values(),*objects['parts'].values()])
    rows={}
    for step in (2,4,6,8):
        # Motion begins at the mouth. This is not a calculated insertion depth.
        move=swept(start,[-1,0,0],step)
        offset=[x-step if n in (0,3)else x for n,x in enumerate(start)]
        rise=swept(offset,[0,1,0],30)
        checks=dict(out=measure(move),up=measure(rise))
        assert all(not g['flags']for c in checks.values()for g in c.values())
        checks['up']['parts_with_header']=compare(rise,{ref:bbox(parts[ref]['bounds'])})
        assert not checks['up']['parts_with_header']['flags']
        assert checks['out']['plugs']['nearest'][1]==right
        rows[str(step)]=dict(test=checks,move=move,rise=rise,offset=offset)
    assert rows['6']['test']['out']['plugs']['nearest']==(2.9,right)
    return dict(trials=rows,chosen='6',additional_height_mm=30,highest_body_mm=tall,
      sources={k:hashlib.sha256((E/(k+'.json')).read_bytes()).hexdigest()for k in ('withdrawal','poses','mating','plug_space','clearance','power_case')},
      note='Full loose projection only. Show the body 6 mm away from its header and 30 mm above the loose position. The second movement also checks its own header. This illustrates the shape with no cable attached. Hold the actual engagement, wire bend, contact and removal sequence.',physical=False,approved=False)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--save'])
    result=loose_body()
    print(result['trials']['6'])
    f=E/'loose.json';s=json.dumps(result,indent=1,sort_keys=True)+'\n'
    if '--save'in sys.argv:f.write_text(s)
    assert f.read_text()==s
