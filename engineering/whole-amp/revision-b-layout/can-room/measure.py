"""Rebuild the current C29 and C30 room check with assertions enabled."""
from pathlib import Path
import json
import basis,model,drawing

OUTPUT=basis.HERE/'evidence'


def products():
    d=basis.load()
    result=model.geometry(d)
    plots=drawing.plan(result)
    code=[Path(m.__file__).resolve()for m in (basis,model,drawing)]+[Path(__file__).resolve()]
    files={**basis.FILES,**{p.name:p for p in code}}
    assert d['sha256']=={k:basis.digest(p)for k,p in basis.FILES.items()}
    result.update(units='mm and degrees unless a field states otherwise. Temperatures in degrees Celsius.',
        status='Geometric trial. No installed cooling or pressure relief qualification.',
        hardware_verified=False,release=False,
        files={str(p.relative_to(basis.L)):basis.digest(p)for p in files.values()})
    return {'room.json':json.dumps(result,indent=2,allow_nan=False)+'\n','plan.svg':plots}


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    for name,content in products().items():(OUTPUT/name).write_text(content,encoding='utf-8')
    print('measure.py · 212 Power and 140 Main courtyards · 2 cylinders · 2 Main openings')
