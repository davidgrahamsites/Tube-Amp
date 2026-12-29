"""Run KiCad ERC, DRC and schematic parity on the three assembled review projects."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,json,subprocess,re
from board_set import E,L,BASE,OUT,NAME,prior,sha,read,source,issue,prepare,HOLD,p
VERSION=BASE['kicad']


def validate(cli,tag,folder):
    root=OUT/tag
    stem=root/NAME[tag]
    cfg=read(stem.with_suffix('.kicad_pro'))
    assert not cfg['board']['design_settings']['drc_exclusions']
    libs={}
    for k in ('fp','sym'):
        uris=re.findall(r'\(uri "([^"]+)"\)',(root/(k+'-lib-table')).read_text())
        for uri in uris:
            assert uri.startswith('\x24{KIPRJMOD}/')
            path=(root/uri.split('/',1)[1]).resolve()
            assert path.exists()and path.is_relative_to(L.parents[2].resolve())
            libs[uri]=str(path.relative_to(L.parents[2].resolve()))
    assert len(libs)==7,libs
    total={}
    for key,cmd,extra in [('sch','erc',[]),('pcb','drc',['--all-track-errors','--schematic-parity'])]:
        dest=folder/(tag+'-'+key+'.json')
        board=stem.with_suffix('.kicad_'+key)
        argv=[cli,key,cmd,*extra,'--format','json','--severity-all','--exit-code-violations','-o',dest,board]
        print('validate.py',tag,cmd,flush=True)
        a=subprocess.run(argv,capture_output=True,text=True)
        if a.returncode:print(a.stdout[-500:],a.stderr[-500:])
        record=read(dest)
        assert record['kicad_version']==VERSION
        result=dict(exit=a.returncode,severities=record['included_severities'])
        if key=='pcb':
            result.update(**{k:len(record[k])for k in ('violations','unconnected_items','schematic_parity','ignored_checks')})
        else:
            result.update(inherited_ignored=[c['key']for c in record['ignored_checks']],sheets=len(record['sheets']),
                violations=sum(len(s['violations'])for s in record['sheets']))
            assert result['sheets']==len(list(root.glob('*.kicad_sch')))
        expected={**BASE['checks'][key]}
        if key=='sch':expected['sheets']=result['sheets']
        assert result==expected,(tag,result)
        total[key]=result
    return dict(board_hash=sha(stem.with_suffix('.kicad_pcb')),project_hash=sha(stem.with_suffix('.kicad_pro')),
         rules_hash=sha(stem.with_suffix('.kicad_dru')),libraries=libs,checks=total)


def run(cli,root,readonly):
    assert subprocess.check_output([cli,'version'],text=True).strip()==VERSION
    stage,stamp,inventory=prepare(root,cli,readonly)
    print('validate.py',len(inventory),'native files',flush=True)
    with TemporaryDirectory(prefix='board-set-review-')as d:
        tests={k:validate(cli,k,Path(d))for k in NAME}
    assert tests['power']['checks']==BASE['checks']
    assert stamp==source()and inventory==prior.content(OUT)
    if not readonly:assert prior.content(root)==stage['candidate']
    result=dict(parent=sha(p.RECORD),identity=sha(E/'identity.json'),method=sha(Path(__file__)),inputs=stamp,
        checks=tests['power']['checks'],staging=stage,boards=tests,candidate=inventory,board_hash=tests['power']['board_hash'],
        main_copper_changed=False,reverb_copper_changed=False,kicad=VERSION,**HOLD)
    issue('project',result,readonly)
    print('validate.py',len(inventory),'files',sum(q['checks']['sch']['sheets']for q in tests.values()),'sheets',flush=True)


if __name__=='__main__':
    assert __debug__
    verify=sys.argv[2]=='--check'
    run(sys.argv[1],OUT if verify else Path(sys.argv[2]),verify)
