"""Check the U1B route against the component tolerance and stray assumptions of the saved study."""
from pathlib import Path
from math import hypot,pi,sqrt
import json,sys
import plan_h as design
from plan_h import HERE,E,G,PCB,sha,read,save,BLOCK

def route():
    seal=read(E/'seal.json')
    assert seal['files'][PCB]==sha(HERE/'board'/PCB)
    assert seal['evidence']['copper.js']==sha(E/'copper.js')
    body=(E/'copper.js').read_text()
    pcb=json.loads(body.split('=',1)[1].strip().rstrip(';'))
    assert pcb['hash']==seal['files'][PCB]
    assert pcb['parts']['U1']['pins']['7']=='EQMID'
    setup=read(G/'evidence'/'geometry.json')['stack_mm']
    distance={i:setup[j][2]for i,j in [(0,1),(7,13)]}
    assert all(v>0 for v in distance.values())
    paths={}
    for key in ['EQMID','FB','COMP']:
        spans=[(z,w,hypot(x-u,y-v))for n,z,w,(x,y),(u,v)in pcb['tracks']if n==key]
        land=[]
        for ref,row in pcb['parts'].items():
            for k,x,y,w,h,*_ in row['pads']:
                if row['pins'].get(k)==key:
                    land.append((7 if row['pose'][3:]==['B']else 0,w*h))
        trace=sum(w*d/distance[z]for z,w,d in spans)
        pads=sum(a/distance[z]for z,a in land)
        paths[key]=dict(trace_mm=sum(d for _,_,d in spans),traces=len(spans),pad_count=len(land),
            holes=sum(1 for row in pcb['vias']if row[0]==key),
            trace_area_mm2=sum(w*d for _,w,d in spans),pad_area_mm2=sum(a for _,a in land),
            plane_pF=.0088541878128*4.2*(trace+pads))
    assert paths['FB']['pad_count']==3 and paths['FB']['holes']==1
    assert paths['COMP']['pad_count']==2 and paths['COMP']['holes']==0
    assert paths['EQMID']['pad_count']==8
    trial=HERE.parent/'stability-review'/'board.py'
    assert '6 if heavy else 3' in trial.read_text()
    # Use initial catalog tolerances. Exclude long-term drift and solder stress.
    corners=[(r,c)for r in (.999,1.001)for c in (.95,1.05)]
    pole=[1/(2*pi*499*r*2.2e-9*c)for r,c in corners]
    powers={str(t):.1*(155-t)/85 for t in (70,100)}
    return dict(**BLOCK,layout=pcb['hash'],source_approximation=sha(trial),paths=paths,
        facing_dielectric_mm=distance,relative_permittivity=4.2,via_and_fringe_included=False,
        FB_assumption_pF=[3,6],FB_unallocated_to_3pF=3-paths['FB']['plane_pF'],
        pole_Hz=[min(pole),1/(2*pi*499*2.2e-9),max(pole)],
        high_noise_gain=[1+.999/1.001,2,1+1.001/.999],available_W=powers,
        resistance_limit_Vrms={k:sqrt(499*.999*w)for k,w in powers.items()})


if __name__=='__main__':
    assert __debug__
    value=route()
    save(E/'feedback.json',value,'--check'in sys.argv)
    print('feedback_check.py',value['paths']['FB'],value['pole_Hz'])
