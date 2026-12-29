"""Check both bridge conduction states and send numerical fields to the offline reader."""
from adapter import actual,version,finish,before,ROOT,E,AMP,read,dump,RHO,sha,pcb,loop,Path
from dissipation import fields,summarize
import numpy as np
import sys


def save_grid(path,result):
    g=result.network.grid
    arrays={'grid':[g.x0,g.y0,g.h]}
    layers=[]
    for f,w in fields(result):
        q=np.nan_to_num(f.j)
        m=float(w.sum()*g.h**2)
        if m<1e-9:continue
        arrays[f.name]=np.stack((q,w,f.copper,f.terminal)).astype(np.float32)
        layers.append(dict(layer=f.name,foil_mW=m,cell_max_mW_mm2=float(w.max()),cell_max_A_mm2=float(q.max())))
    assert layers
    np.savez_compressed(path,**arrays)
    return layers


def study(folder):
    rev=version()
    case=read(ROOT/'comparison.json')
    b=actual('power')
    f=pcb('power')
    data=dict(revision=rev,pcb_sha256=sha(f),definition_hash=sha(ROOT/'comparison.json'),
              rho_ohm_mm2_per_m=RHO,rms_A=AMP,temperature_input_C=80,release=False,results={})
    for key,board,wall in (('original',before(b,case),20),('now',b,20),('thin',finish(b),15)):
        for name,pins in case['loops'].items():
            group=data['results'].setdefault(key,{})
            notes=group[name]=dict(sequence=pins)
            for step,label in [(.10,'base'),(.05,'fine')]:
                result=loop(board,name,pins,step,wall=wall)
                calc=notes[label]=summarize(result)
                if label=='fine':
                    a=notes['base']['resistance_mohm']
                    notes['change_percent']=100*(calc['resistance_mohm']/a-1)
                    notes['layers']=save_grid(folder/(key+'-'+name+'.npz'),result)
                    assert abs(sum(s['foil_mW'] for s in notes['layers'])-calc['foil_mW'])<1e-6
                print('bridge.py',key,name,label,round(calc['resistance_mohm'],5),
                      round(calc['dissipation_mW'],4),round(calc['barrel_mW'],4),flush=True)
                del result
    data['pads']=[dict(id=p.ref+'.'+p.number,x=p.x,y=p.y) for p in b.pads()
        if p.net in {r[0] for r in case['tracks']}]
    dump(E/'bridge.json',data)


if __name__=='__main__':
    study(Path(sys.argv[1]))
