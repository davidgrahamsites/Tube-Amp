"""Rebuild the Power resistance paths and transfer matrices on the corrected, filled board."""
import json,sys,runpy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import numpy as np
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
M=L/'mated-review'
POWER=M/'power/PowerControl_B.kicad_pcb'
PRE=L/'boards-review/power/PowerControl_B.kicad_pcb'
SOURCE=E/'revised.json'
OUT=E/'power-paths.json'
TABLE=E/'power-paths.npz'
C=L/'current'
MATCH=L/'mating/factory/mesh.py'
sys.path[:0]=[str(L/'board-heat'),str(C)]
import board_paths as base
from board_paths import read,sha,HOLD
from adapter import load_board,version,finish
from branches import solve
from ports import response
from foil import analyze
WIDE=base.CAN/'evidence/wide-branches.json'
BRANCH=L/'evidence/power-branches.json'
DRIVE=base.COPPER
GROUND='GND'
CONTROL=E/'breaker.json'
IMPACT=['BRK_OUT','+5V']
ORDER=['BRK_OUT','+5V','+12V','U4_FILTERED_IN','U4_SAFE','U5_FILTERED_IN','U5_FEED_MID','CTRL_RAW']
COMPARE=L/'power-fit-review'/POWER.relative_to(M)


def checked():
    abc=read(SOURCE)
    assert all(sha(M/k)==v for k,v in abc['candidate'].items())
    assert abc['boards']['power']['board_hash']==sha(POWER)and abc['control']==sha(E/'project.json')
    assert all(sha(L/k)==v for k,v in abc['correction_inputs'].items())
    assert tuple(read(CONTROL)[k]for k in ('control','trial'))==(sha(PRE),sha(COMPARE))
    assert not any(abc[k]for k in HOLD)
    assert sha(PRE)==base.check()
    return sha(POWER)


def stamp():
    names=[SOURCE,CONTROL,Path(__file__),MATCH,MATCH.with_name('work.py'),WIDE,BRANCH,DRIVE,
        base.TABLE,base.PLANE,Path(base.__file__),Path(base.fit.__file__),C/'points.json',
        *[C/(n+'.py')for n in ('branches','foil','adapter','dissipation','ports','enable')]]
    return dict(inputs={str(p.relative_to(L)):sha(p)for p in names},revision=version(),prior=sha(PRE),
        pcb_hash=checked(),**HOLD)


def compare():
    with patch.object(sys,'path',[str(MATCH.parent),*sys.path]):
        digest=runpy.run_path(str(MATCH))['digest']
    native=load_board(POWER)
    assert not native.warnings and not native.stackup.defaults_used and len(native.edge.interiors)==2
    before=read(DRIVE)['copper']
    prior=digest(load_board(COMPARE))
    current=digest(native)
    assert set(before)==set(prior)==set(current)and len(current)==117
    edits=sorted(k for k in current if current[k]!=prior[k])
    assert edits==sorted(IMPACT),edits
    changed=sorted(k for k in current if before[k]!=current[k])
    assert len(changed)==22 and GROUND in changed and set(ORDER)<=set(changed),changed
    return native,current,changed


def rows():
    with TemporaryDirectory()as td:
        folder=Path(td)
        base.join(folder,*base.records())
        f=read(folder/'power-foil.json')['groups']
        p=read(folder/'power-ports.json')['groups']
        en=read(folder/'power-enable.json')['group']
    assert en['net']=='CTRL_RAW'and en['anchor']=='JC021.1'and en['sinks']==['JC032.1','U6.5','U6.6']
    b=read(BRANCH)['groups']
    b.update(read(WIDE)['groups'])
    b.update(read(DRIVE)['groups'])
    return f,p,en,b


def branch(board,thin,name,prior):
    result=[]
    h=prior['cell_mm']
    assert min(t.width for t in thin.tracks if t.net==name)>=3*h
    for old in prior['paths']:
        a,b=old['source'],old['sink']
        r=dict(source=a,sink=b)
        for mode,model,wall in [('nominal',board,20),('reduced',thin,15)]:
            val=r[mode]=solve(model,name,a.split('+'),b.split('+'),prior['amp'],h,wall)
            assert val['residual']<1.e-6 and not val['warnings']
        result.append(r)
    worst=max(r['reduced']['mohm']for r in result)
    return dict(prior,paths=result,worst_mohm=worst,within_copper_budget=worst<prior['budget_mohm'])


def build():
    code=stamp()
    f,p,en,b=rows()
    board,current,changed=compare()
    thin=finish(board)
    foils,branches,ports,arrays={},{},{},{}
    for net in ORDER+sorted(set(changed)-{GROUND,*ORDER}):
        old=f[net]
        pair=old['source'],old['sink']
        basis=None
        if net in b:
            paths=branches[net]=branch(board,thin,net,b[net])
            basis,=[k['reduced']['mohm']for k in paths['paths']if (k['source'],k['sink'])==pair]
            print('power_paths.py',net,'worst',paths['worst_mohm'],'of',paths['budget_mohm'],paths['within_copper_budget'],flush=True)
        assert (basis is not None)==old['allocated']
        job=net,*pair,net,old['calculation_A'],old['grid_mm'],basis,old['method']
        row=foils[net]=analyze('power',thin,job)
        assert row['residual']<1.e-6 and not row['warnings']
        for key,spec in [(net,p.get(net)),('enable',en if net=='CTRL_RAW'else None)]:
            if spec is None:continue
            ports[key],arrays[key]=response(thin,net,[spec['anchor'],*spec['sinks']],spec['grid_mm'])
        print('power_paths.py solved',len(foils),'of 21',net,row['mohm'],flush=True)
    assert code==stamp()
    np.savez_compressed(TABLE,**arrays)
    report=dict(**code,copper=current,changed=changed,from_fit=IMPACT,branches=branches,foil=foils,ports=ports,table=sha(TABLE))
    OUT.write_text(json.dumps(report,allow_nan=False,sort_keys=True)+'\n')


def validate(deep=False):
    q=read(OUT)
    assert all(q[k]==v for k,v in stamp().items())and sha(TABLE)==q['table']
    if deep:
        _,current,changed=compare()
        assert q['copper']==current and q['changed']==changed
    f,p,en,b=rows()
    names=set(q['changed'])
    assert len(names)==22 and set(q['foil'])==names-{GROUND}
    assert set(q['branches'])==names&set(b)and len(q['branches'])==18
    for k,spec in q['branches'].items():
        assert all(spec[t]==b[k][t]for t in ('budget_mohm','amp','cell_mm'))
        assert spec['worst_mohm']==max(v['reduced']['mohm']for v in spec['paths'])
        assert spec['within_copper_budget']==(spec['worst_mohm']<spec['budget_mohm'])
    for k,r in q['foil'].items():
        assert all(r[key]==f[k][key]for key in ('net','source','sink','allocated','method','grid_mm','calculation_A'))
        assert not r['warnings']and r['residual']<1.e-6
        assert abs(r['watts']-r['mohm']*.001*r['calculation_A']**2)<1.e-5*r['watts']
    with np.load(TABLE,allow_pickle=False)as data:
        assert set(data.files)==set(q['ports'])==(names&set(p))|{'enable'}
        for k,r in q['ports'].items():
            prior=en if k=='enable'else p[k]
            assert all(r[n]==prior[n] for n in ('net','anchor','sinks','elements','grid_mm'))
            assert r['residual']<1.e-6
            a=np.array(r['terminal_ohm'])
            expected=[a[i,i]if i==j else a[i,j]+a[j,i]for i,j in r['elements']]
            matrix=data[k]
            assert np.isfinite(matrix).all()and matrix.shape==(r['rows'],4+len(expected))
            np.testing.assert_allclose(matrix[:,4:].sum(axis=0),expected,atol=1.e-9,rtol=3.e-5)
    return q


if __name__=='__main__':
    assert __debug__
    if '--check'not in sys.argv:build()
    result=validate('--check'in sys.argv)
    print('power_paths.py did not meet limits',[k for k,r in result['branches'].items()if not r['within_copper_budget']],flush=True)
