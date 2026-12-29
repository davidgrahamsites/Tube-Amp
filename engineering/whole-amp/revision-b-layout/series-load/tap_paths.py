"""Read the separate LT3086 power and shutdown terminals on the latest three Power layouts."""
import numpy as np
from feed_limits import *
sys.path.insert(0,str(L/'installed-heat'))
import power_paths as pc

COPPER=L/'installed-heat/evidence/power-paths.json'
MAT=COPPER.with_suffix('.npz')
TRIALS={'mated':COPPER,'film':L/'film-heat/evidence/paths.json','direct':L/'direct-return/evidence/paths.json'}
LEDGER=R/'evidence/conductor-ledger.csv'
OUT=E/'local-paths.json'


def paths():
    with LEDGER.open()as src:
        budget={r['net']:r for r in csv.DictReader(src)if r['drawing']=='power'}
    fields=['CTRL_RAW','NEG_RAW','+15V','-15V']
    inputs=[*TRIALS.values(),MAT,LEDGER,Path(__file__),Path(pc.__file__),pc.BRANCH,
            L/'current/ports.py',L/'current/adapter.py',L/'current/branches.py',L/'current/dissipation.py']
    docs={name:read(f)for name,f in TRIALS.items()}
    d=docs['mated']
    assert sha(MAT)==d['table']and pc.version()==d['revision']
    hashes={}
    for name,book in docs.items():
        f=L/(name+'-review')/'power/PowerControl_B.kicad_pcb'
        hashes[name]=sha(f)
        assert hashes[name]==book['pcb_hash'] and not book['release']
        for key in fields:assert book['copper'][key]==d['copper'][key]
    ctrl=d['ports']['enable']
    assert ctrl['sinks']==['JC032.1','U6.5','U6.6']and ctrl['anchor']=='JC021.1'
    assert ctrl['net']=='CTRL_RAW' and ctrl['residual']<1.e-6
    r=np.array(ctrl['terminal_ohm'])
    assert min(np.linalg.eigvalsh(r))>0 and np.abs(r-r.T).max()<1.e-9
    with np.load(MAT,allow_pickle=False)as z:m=z['enable']
    target=np.array([r[i,j]if i==j else r[i,j]+r[j,i] for i,j in ctrl['elements']])
    assert np.abs(m[:,4:].sum(axis=0)-target).max()<1.e-9
    # Solve on the review drawing in the project, independent of the cached copy.
    native=pc.load_board(L/'direct-review/power/PowerControl_B.kicad_pcb')
    assert not native.warnings and len(native.tracks)==1069
    thin=pc.finish(native)
    old=read(pc.BRANCH)['groups']
    supply={}
    for key,a,b in [('+15V','U6.3','J1102.1'),('-15V','U7.3','J1102.3'),('NEG_RAW','JC022.2','U7.2')]:
        ref=d['branches'].get(key,old[key])
        rec,=[o for o in ref['paths']if (o['source'],o['sink'])==(a,b)]
        out={}
        for label,board,wall in [('nominal',native,20),('reduced',thin,15)]:
            q=pc.solve(board,key,[a],[b],ref['amp'],ref['cell_mm'],wall)
            assert abs(q['mohm']-rec[label]['mohm'])<1.e-5,(key,q['mohm'],rec[label]['mohm'])
            assert not q['warnings']and q['residual']<1.e-6
            out[label]=q
        supply[key]=dict(source=a,sink=b,grid_mm=ref['cell_mm'],results=out)
        print('tap_paths.py',key,a,b,[q['mohm'] for q in out.values()],flush=True)
    # Rebuild all three independent current columns on the same board.
    repeat,table=pc.response(thin,'CTRL_RAW',[ctrl['anchor'],*ctrl['sinks']],ctrl['grid_mm'])
    assert repeat['elements']==[tuple(z) for z in ctrl['elements']]
    assert np.abs(np.array(repeat['terminal_ohm'])-r).max()<1.e-9
    assert abs(repeat['conservation_ohm'])<1.e-9
    assert np.abs(table[:,4:].sum(axis=0)-target).max()<1.e-9
    limits={k:dict(probe_A=float(budget[k]['assumed_A']),target_mV=float(budget[k]['assumed_A'])*float(budget[k]['allowed_mohm']))for k in fields}
    assert [limits[k]['target_mV'] for k in fields]==[15.,15.,50.,50.]
    return dict(boards=hashes,limits=limits,positive=ctrl,series=supply,revision=d['revision'],
        inputs={str(f.relative_to(R.parent)):sha(f) for f in inputs},**HOLD)


if __name__=='__main__':
    assert __debug__
    data=paths()
    if '--check'in sys.argv:
        prior=read(OUT)
        for n in prior['series']:
            for key,q in data['series'][n]['results'].items():
                z=prior['series'][n]['results'][key]
                assert q.keys()==z.keys() and all(q[k]==z[k] or abs(q[k]-z[k])<1.e-8 for k in z)
                q.update(z)
        assert data==prior
    else:OUT.write_text(json.dumps(data,sort_keys=True,allow_nan=False,indent=1)+'\n')
    print('tap_paths.py confirmed',data['boards']['direct'][:12])
