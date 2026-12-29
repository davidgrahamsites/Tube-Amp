"""Project two hypothetical constant R17 powers on the T05-E solder lands. No switch timing credit."""
from pathlib import Path
import sys,json,gc
import numpy as np
import thermal_e as t
from thermal_e import mat,m,trays,read,sha,E
PART='R17'
R_MIN=9900.
LEVELS=(7.875,16.25)
OUT=E/'r17-response.json'


def geometry(work,mode,h):
    thin=mode=='thin'
    spec=mat.load(work,thin,h)
    grid=mat.common.solid.Grid.create('T05',spec,0)
    board,_,_=m.n.build(thin)
    parts=mat.terminals(board,grid)
    assert len(parts)==58 and abs(parts[PART][1].sum()-1)<1.e-10
    return spec,parts


def study(spec,parts,air):
    model=mat.plate.Plate(spec,air,parts)
    nodes,weights=parts[PART]
    rhs=np.zeros(model.size)
    power=max(LEVELS)**2/R_MIN
    np.add.at(rhs,nodes,power*weights)
    row,v,_,_=model.calculate(rhs)
    assert abs(row['total_W']-power)<1.e-12 and abs(sum(row['faces_W'].values())-power)<1.e-7
    # Re-solve the smaller load from zero to check superposition in this fixed-conductance model.
    scale=(min(LEVELS)/max(LEVELS))**2
    other,q,_,_=model.calculate(rhs*scale)
    err=float(np.max(abs(q-scale*v)))
    assert err<1.e-6 and abs(other['total_W']-min(LEVELS)**2/R_MIN)<1.e-12
    terminal={key:float(max(v[parts[key][0]])/power) for key in parts}
    return dict(air_C=model.air,contacts=len(nodes),max_rise_K=float(v.max()),K_per_W=terminal,
        max_K_per_W=float(v.max()/power),linearity_error_K=err,high=row,low=other)


def calc(work):
    part=read(m.PROOF/'intent.json')[PART]
    assert part['pins']=={'1':'MID_RAW','2':'BIAS5'} and part['fields']['China code']=='C47115530'
    inputs=[Path(__file__),Path(t.__file__),Path(mat.plate.__file__),m.BOARD,m.PROOF/'seal.json',
          E/'material-nominal.json',E/'material-thin.json']
    scenes=[]
    for metal in ('thin','nominal'):
        for h in (1.,.5,.25,.125):
            spec,terms=geometry(work,metal,h)
            for air in ('open','restricted'):
                result=study(spec,terms,air)
                print('r17_e.py',metal,h,air,result['K_per_W'][PART],result['max_rise_K'],flush=True)
                scenes.append(dict(metal=metal,pitch_mm=h,cooling=air,**result))
                gc.collect()
            del spec,terms
    return dict(assumed_minimum_ohm=R_MIN,voltage_V=list(LEVELS),constant_W=[x*x/R_MIN for x in LEVELS],
        parts=part,source={p.name:sha(p)for p in inputs},cases=scenes,release=False,operation_authorized=False,
        hardware_verified=False,body_temperature_modeled=False,transition_duration_modeled=False)


if __name__=='__main__':
    assert __debug__
    with t.adapted():
        data=calc(m.Cache(sys.argv[1]))
    payload=json.dumps(data,allow_nan=False,separators=(',',':'))+'\n'
    if '--check' not in sys.argv:OUT.write_text(payload)
    assert OUT.read_text()==payload
    print('r17_e.py confirmed',len(data['cases']),max(x['max_rise_K']for x in data['cases']))
