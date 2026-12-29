"""Recompute each changed Main copper path. Keep the original drive terminals for comparison."""
from main_grid import *
import runpy
import numpy as np
MATCH=L/'mating/factory/mesh.py'
from adapter import finish,version
from foil import analyze
from branches import solve
from ports import response
C=L/'current'
FILES=['main-foil','main-ports','physical-ports','main-branches']
GROUND='GND'
PATHS=E/'paths.json'
TABLE=E/'paths.npz'


def stamp():
    docs=[SOURCE/(k+'.json')for k in FILES]+[SOURCE/k for k in ('copper.json','thermal-inputs.json')]
    files=[Path(__file__),MATCH,MATCH.with_name('work.py'),*[C/(f+'.py')for f in
        ('foil','ports','branches','adapter','dissipation','tie')],*docs]
    deps={**inputs(),**{str(f.relative_to(L)):sha(f)for f in files}}
    return dict(pcb_hash=sha(BOARD),prior=sha(PRE),inputs=deps,revision=version(),**HOLD)


def source_rows():
    verify()
    base=read(SOURCE/'thermal-inputs.json')
    assert all(sha(SOURCE/k)==v for k,v in base['products'].items())
    assert base['pcb_hash']==sha(PRE) and base['revision']==version()
    return [read(SOURCE/(k+'.json'))['groups']for k in FILES]


def geometry():
    with patch.object(sys,'path',[str(MATCH.parent),*sys.path]):
        digest=runpy.run_path(str(MATCH))['digest']
    a,b=map(load_board,(PRE,BOARD))
    assert a.stackup==b.stackup and not b.warnings and not b.stackup.defaults_used
    initial,current=map(digest,(a,b))
    assert len(current)==88 and set(current)==set(initial)and initial==read(SOURCE/'copper.json')['copper']['trial']
    changed=sorted(k for k in initial if initial[k]!=current[k])
    assert len(changed)==34 and GROUND in changed
    return b,current,changed


def branch(a,b,name,prior):
    rows=[]
    for before in prior['paths']:
        i,j=before['source'],before['sink']
        now=dict(source=i,sink=j)
        for kind,copy,wall in (('nominal',a,20),('reduced',b,15)):
            r=solve(copy,name,[i],[j],prior['amp'],prior['cell_mm'],wall)
            assert not r['warnings']and r['residual']<1.e-6
            now[kind]=r
        rows.append(now)
    worst=max(r['reduced']['mohm']for r in rows)
    return dict(prior,paths=rows,worst_mohm=worst,within_copper_budget=worst<prior['budget_mohm'])


def build():
    code=stamp()
    f,p,t,b=source_rows()
    a,current,names=geometry()
    thin=finish(a)
    rows,groups={},{}
    matrices={'main-ports':{},'physical-ports':{}}
    arrays={}
    for name in names:
        if name==GROUND:continue
        old=f[name]
        value=None
        if name in b:
            test=groups[name]=branch(a,thin,name,b[name])
            sink=max(test['paths'],key=lambda r:r['reduced']['mohm'])
            value=test['worst_mohm']
            assert (sink['source'],sink['sink'])==(old['source'],old['sink'])
        args=(name,old['source'],old['sink'],name,old['calculation_A'],old['grid_mm'],value,old['method'])
        row=rows[name]=analyze('main',thin,args)
        assert not row['warnings'] and row['residual']<1.e-6
        assert row['allocated']==old['allocated']
        for label,prior in (('main-ports',p),('physical-ports',t)):
            if name not in prior:continue
            spec=prior[name]
            matrix,table=response(thin,name,[spec['anchor'],*spec['sinks']],spec['grid_mm'])
            matrices[label][name]=matrix
            arrays[label+'/'+name]=table
        print('main_paths.py',len(rows),'of 33',name,old['mohm'],row['mohm'],flush=True)
    assert stamp()==code
    np.savez_compressed(TABLE,**arrays)
    data=dict(**code,table=sha(TABLE),copper=current,changed=names,branches=groups,groups=rows,matrices=matrices)
    PATHS.write_text(json.dumps(data,sort_keys=True,allow_nan=False)+'\n')


def validate(recheck=False):
    f,p,t,b=source_rows()
    data=read(PATHS)
    assert all(data[k]==v for k,v in stamp().items())and data['table']==sha(TABLE)
    if recheck:
        _,current,changes=geometry()
        assert data['copper']==current and data['changed']==changes
    names=set(data['changed'])
    assert len(names)==34 and set(data['groups'])==names-{GROUND}
    assert set(data['branches'])==names&set(b)=={'B_EARLY','GRID_A_FEED','COIL_CH','+12V'}
    for name,row in data['groups'].items():
        assert all(row[q]==f[name][q]for q in ('net','source','sink','method','allocated','grid_mm','calculation_A'))
        assert not row['warnings']and row['residual']<1.e-6
        assert abs(row['watts']-row['mohm']*.001*row['calculation_A']**2)<row['watts']*1.e-5
    with np.load(TABLE,allow_pickle=False)as raw:
        wanted=set()
        for kind,ctrl in (('main-ports',p),('physical-ports',t)):
            assert names&set(ctrl)==set(data['matrices'][kind])
            for name,row in data['matrices'][kind].items():
                key=kind+'/'+name
                wanted.add(key)
                assert all(row[q]==ctrl[name][q]for q in ('net','anchor','sinks','elements','grid_mm'))
                vals=raw[key]
                assert vals.shape==(row['rows'],4+len(row['elements']))and np.isfinite(vals).all()
                a=np.array(row['terminal_ohm'])
                sums=vals[:,4:].sum(axis=0)
                expect=[a[i,i]if i==j else a[i,j]+a[j,i]for i,j in row['elements']]
                np.testing.assert_allclose(sums,expect,atol=1.e-9,rtol=.00003)
        assert wanted==set(raw.files)and len(wanted)==7
    return data


if __name__=='__main__':
    assert __debug__
    if '--check'not in sys.argv:build()
    data=validate('--check'in sys.argv)
    print('main_paths.py validated',len(data['groups']),[k for k,q in data['branches'].items()
        if not q['within_copper_budget']],flush=True)
