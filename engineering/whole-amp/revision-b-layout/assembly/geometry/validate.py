"""Run KiCad DRC with zone refill in memory. Bind each result to the exact inputs."""
from references import OUT,digest
from registry import REVIEW,PKG
import os,re,json,sys,subprocess,tempfile
from pathlib import Path
CLI=os.environ.get('KICAD_CLI','/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')
def read(n):return json.loads((OUT/(n+'.json')).read_bytes())
def screen(directory,p):
    out=directory/(p.stem+'-drc.json')
    command=[CLI,'pcb','drc','--refill-zones','--severity-all','--format','json','-o',str(out),str(p)]
    start=digest(p)
    proc=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    if proc.returncode:raise RuntimeError(proc.stdout[-730:])
    result=json.loads(out.read_bytes())
    assert p.name==result['source'] and digest(p)==start
    project=p.with_suffix('.kicad_pro')
    rules=p.with_suffix('.kicad_dru')
    exclusions=json.loads(project.read_bytes())['board']['design_settings'].get('drc_exclusions',[])
    row=dict(board=start,project=digest(project),rules=digest(rules)if rules.is_file()else None,
         kicad=result['kicad_version'],errors=sum(u['severity']=='error' for u in result['violations']),
         warnings=sum(u['severity']=='warning' for u in result['violations']),
         unconnected=len(result['unconnected_items']),total=len(result['violations']),
         excluded=len(exclusions),ignored=result['ignored_checks'],scope=result['included_severities'])
    assert {'warning','error','exclusion'}<=set(row['scope'])
    print(p.name,'errors',row['errors'],'warnings',row['warnings'],'opens',row['unconnected'],'ignored',row['ignored'],'exclusions',row['excluded'],flush=True)
    if row['total']:print(str(result['violations'][:3])[:440],flush=True)
    return row
def check():
    inventory=read('models')
    expected={r['step']:r['sha256']for r in inventory['models'].values()}
    expected.update({r['file']:r['sha256']for r in read('panel_cases').values()})
    assert {k.name:digest(k)for k in PKG.glob('*.step')}==expected
    files=sorted(REVIEW.glob('*.kicad_pcb'))
    cases={v['file']:v['sha256']for v in read('boards').values()}
    cases[read('power_fit')['board']]=read('power_fit')['sha256']
    cases.update({read(key+'_board')['model']:read('render')[key]['source']for key in ['direct','panel']})
    assert {p.name:digest(p)for p in files}==cases
    with tempfile.TemporaryDirectory() as tmp:
        data={p.stem:screen(Path(tmp),p)for p in files}
    record=dict(adapter='kicad-cli pcb drc --refill-zones --format json --severity-all',geometry_only=True,schematic_parity=False,release=False,
        package_files=len(expected),local_library={p.name:digest(p)for p in sorted((REVIEW/'Renegade_P1.pretty').glob('*.kicad_mod'))},
        table=digest(REVIEW/'fp-lib-table'),boards=data)
    assert all(v['unconnected']==v['total']==v['excluded']==0 for v in data.values())
    result=json.dumps(record,sort_keys=True,indent=2)+'\n'
    path=OUT/'drc.json'
    if sys.argv[1:]==['--save']:path.write_text(result)
    assert path.read_text()==result
if __name__=='__main__':
    assert __debug__
    check()
