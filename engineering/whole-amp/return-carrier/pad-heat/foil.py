"""Separate steady-state foil study. Preserve all original geometry controls unchanged."""
from pathlib import Path
import sys
import json
import calculate as first
import foil_topology as topology
import network
import patterns

HERE=Path(__file__).resolve().parent
INPUT=HERE/'foil.json'


def run():
    assert __debug__
    recipe=json.loads(INPUT.read_bytes())
    plan=json.loads(first.PLAN.read_bytes())
    assert first.digest(first.OUT)==recipe['controls_sha256']
    archive=json.loads(first.OUT.read_bytes())
    assert sum(map(len,archive['cases'].values()))==90
    for name,h in archive['inputs'].items():assert first.digest(HERE/name)==h
    layout=dict(patterns.layouts(plan))['selected']
    meta=topology.verify(plan,recipe)
    data={}
    scripts=[Path(__file__),INPUT,first.PLAN,Path(topology.__file__),Path(network.__file__),Path(patterns.__file__)]
    source={p.name:first.digest(p)for p in scripts}
    for outer,spec in recipe['foil_cases'].items():
        records={}
        for name,change in recipe['trials'].items():
            c={**plan['base'],**change,'foil_um':spec['foil_um'],'outer_gap':recipe['outer_gap_mm'],
               'clearance':recipe['reference']['rule_gap_mm'],'study':'foil'}
            radius=c.get('rounding',recipe['nominal_smoothing_radius_mm'])
            void,model=topology.contour(plan,recipe,layout,radius)
            power,grid_area=topology.power_mask(plan,c,void)
            c['power']=power
            result=network.response(plan,layout,c)
            assert abs(result['core_mm']-spec['core_mm'])<1.e-10
            records[name]=dict(**result,grid_power_before_drilling_mm2=grid_area,
                         power_omitted=bool(change.get('remove_power')),contour=model)
        base,alt=records['refined'],records['refined_alt']
        assert base['contour']['area_delta_mm2']>0>alt['contour']['area_delta_mm2']
        assert base['grid_power_before_drilling_mm2']>recipe['reference']['power_mm2']>alt['grid_power_before_drilling_mm2']
        data[outer]=dict(outer_um=int(outer),layers=spec,conditions=meta,results=records,
           inputs=source,controls_sha256=recipe['controls_sha256'],unit_W=1.,hardware_verified=False,release=False)
    assert topology.verify(plan,recipe)==meta and first.digest(first.OUT)==recipe['controls_sha256']
    return data


if __name__=='__main__':
    studies=run()
    for foil,study in studies.items():
        out=HERE/'evidence'/f'foil-{foil}.json'
        if '--save'in sys.argv:out.write_text(json.dumps(study,sort_keys=True,indent=1,allow_nan=False)+'\n')
        first.match(study,json.loads(out.read_bytes()))
    for row in studies['35']['results']:
        a,b=[x['results'][row]['local_K_W']for x in studies.values()]
        print(row,*[round(v,5)for v in (a,b,a-b,100*(1-b/a))])
