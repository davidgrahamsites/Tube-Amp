"""Expose the four built-in ERC checks skipped in the B1 drawing. Use scratch projects only."""
from native_jobs import *
from tempfile import TemporaryDirectory
from collections import Counter
def review():
    import native_jobs as base
    out={}
    with TemporaryDirectory(prefix='b1-rules-') as tmp:
        work=Path(tmp)/'engineering/whole-amp/revision-b-layout/mated-review'
        shutil.copytree(BASE,work)
        for rel in ['../../revision-b/cad/library','../../../component-selection/footprints','../../libraries','../../three-board-layout/packages']:
            at=(work/rel).resolve()
            at.parent.mkdir(parents=True,exist_ok=True)
            at.symlink_to((BASE/rel).resolve(),target_is_directory=True)
        for key,s in BOARDS.items():
            f=work/key/(s+'.kicad_pro')
            d=read(f)
            assert 'erc' not in d
            added=receipt()['boards'][key]['checks']['sch']['inherited_ignored']
            d['erc']={'rule_severities':{rule:'warning' for rule in added}}
            f.write_text(json.dumps(d))
            def go(*args):
                result=subprocess.run([CLI,*args],cwd=f.parent,capture_output=True,text=True)
                if result.returncode:raise ValueError(result.stderr)
            go('sch','erc','--severity-all','--format','json','-o','strict.json',s+'.kicad_sch')
            x=read(f.parent/'strict.json')
            rows=[dict(page=p['path'],**v)for p in x['sheets']for v in p['violations']]
            print(key,len(x['sheets']),x['ignored_checks'],Counter(v['type'] for v in rows),str(rows[:1])[:300],flush=True)
            assert not x['ignored_checks']
            out[key]=dict(enabled=added,sheets=len(x['sheets']),issues=rows)
    return out
if __name__=='__main__':
    data=review()
    f=E/'strict.json'
    if sys.argv[1:]==['--save']:f.write_text(json.dumps(data,indent=1,ensure_ascii=False)+'\n')
    else:assert sys.argv[1:]==['--check'] and data==read(f)
