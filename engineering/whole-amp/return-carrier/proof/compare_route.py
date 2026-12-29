"""Keep the two earlier resistance trials and compare the short route at the selected foil thickness."""
from pathlib import Path
import json,math,sys
import legs_dc as a
from adapter import sha,version,read

D=a.D
E=D/'evidence'
OUT=E/'foil-trials.json'
BO=D/'board/T05_Return.kicad_pcb'


def analyze(data):
    assert data['loopviz']==version()
    assert not data['hardware_verified'] and not data['release']
    summaries={}
    for ix,(key,rows)in enumerate(data['runs'].items()):
        assert len(rows)==6
        assert {row['board'] for row in rows}=={data['boards'][key]}
        assert all(row['reader']==data['loopviz']and not row['hardware_verified']and not row['release']for row in rows)
        for thin in (0,1):
            subset=[q for q in rows if q['thin']==bool(thin)]
            assert [r['pitch_mm'] for r in subset]==[.07,.05,.035]
            assert all(abs(q['foil']-[.035,.030][thin]*(2 if ix==2 else 1))<1.e-12 for q in subset)
            for leg in ('P','N'):
                levels=[q['paths'][leg]['to_j3_mohm']for q in subset]
                for q in subset:
                    paths=q['paths'][leg]
                    assert abs(paths['to_j3_mohm']-paths['driver']['mohm']-paths['after_inductor']['mohm'])<1.e-7
                    assert max(p['residual']for p in paths.values()if isinstance(p,dict))<1.e-6
                change=abs(levels[-1]/levels[-2]-1)
                assert change<.02
                summaries[f'{key}-{thin}-{leg}']=dict(through_mohm=levels[-1],fraction_step_change=change)
                if ix==2:
                    q=summaries[f'short-35-{thin}-{leg}']
                    assert math.isclose(levels[-1]*2,q['through_mohm'],rel_tol=1.e-6)
    return summaries


def save(cache):
    original=read(cache/'route-basis.json')
    assert all(not original['clearance'][n]for n in ['ignored_checks','schematic_parity','violations','unconnected_items'])
    current=sha(cache/'T05_Return.kicad_pcb')
    boards={'first-35':original['original'],'short-35':original['shorter'],'short-70':current}
    assert sha(BO)in (boards['first-35'],current)
    assert current==read(cache/'native.json')['board_sha256']
    doc=dict(boards=boards,runs={},loopviz=version(),calculator=sha(Path(a.__file__)),release=False,hardware_verified=False)
    for key,identity in boards.items():
        doc['runs'][key]=[read(cache/f'foil-{identity[:10]}-{thin}-{h}.json')for thin in (0,1) for h in (.07,.05,.035)]
    doc['summary']=analyze(doc)
    tee=read(cache/'junctions.json')
    assert tee['board']==current and tee['cells_hash']==sha(cache/'junctions.npz')
    assert len(tee['rows'])==6
    for row in tee['rows']:
        assert sum(g['star_mohm']['to_J3']for g in row['legs'].values())<5.4
        for leg in row['legs'].values():
            star=leg['star_mohm']
            assert star['driver']+star['from_choke']<4.2
    OUT.write_text(json.dumps(doc,indent=1)+'\n')
    for suffix in ('json','npz'):
        f='junctions.'+suffix
        (E/f).write_bytes((cache/f).read_bytes())
    print('compare_route.py',len(doc['summary'])*3,'path trials')


def check():
    d=read(OUT)
    assert d['summary']==analyze(d)and d['calculator']==sha(Path(a.__file__))
    state=read(E/'junctions.json')
    assert state['board']==sha(BO)==d['boards']['short-70']
    assert state['cells_hash']==sha(E/'junctions.npz')
    print('compare_route.py',state['board'][:10],len(state['rows'])*2,'three-terminal checks')


if __name__=='__main__':
    if sys.argv[1]=='--check':check()
    else:save(Path(sys.argv[1]))
