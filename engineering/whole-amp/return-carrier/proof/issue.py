"""Issue the reviewed files only. Refuse to overwrite a local change or unexpected project file."""
from pathlib import Path
from hashlib import sha256
import json,re,sys
import native_audit as audit
from protected import D,identities

OUT=D/'board'
E=D/'evidence'
RECORD=E/'seal.json'
BASE='T05_Return'


def read(f):
    return json.loads(f.read_bytes())


def digest(f):
    return sha256(f.read_bytes()).hexdigest()


def native(folder):
    paths=[f for f in folder.glob('*.kicad_*')if f.suffix in ('.kicad_pcb','.kicad_sch','.kicad_pro','.kicad_sym')]
    paths+=[folder/x for x in ('sym-lib-table','fp-lib-table')]
    paths+=list((folder/'T05_Study.pretty').glob('*.kicad_mod'))
    paths.append(folder/'T05_Study.pretty/CONTEXT.md')
    assert len(paths)==13 and all(f.is_file()for f in paths)
    return {str(p.relative_to(folder)):digest(p)for p in sorted(paths)}


def locked():
    assert identities()==read(E/'protected.json')
    if RECORD.exists():assert native(OUT)==read(RECORD)['files'],'Native changes in the project. Review manually.'
    else:assert not [x for x in OUT.iterdir()if x.name not in ('CONTEXT.md','.DS_Store')]


def check():
    locked()
    data=read(RECORD)
    assert all(digest(E/k)==v for k,v in data['evidence'].items())
    assert all(digest(D/k)==v for k,v in data['design'].items())
    assert read(E/'native.json')==audit.verify(OUT,E)
    assert read(E/'identity.json')['components']==read(E/'pin-map.json')
    assert len(read(E/'schematic-visual-audit.json')['sheets'])==5
    assert 'PASS: connectivity matches exactly (141 net pin memberships).' in (E/'connectivity.log').read_text()
    print('issue.py',len(data['files']),'native files',len(data['evidence']),'receipts',len(data['design']),'design inputs',data['revision'])


def save(path,data):
    path.write_text(json.dumps(data,indent=1,ensure_ascii=False)+'\n')


def issue(home):
    assert home.is_absolute() and D not in home.parents
    locked()
    candidate=native(home)
    assert read(home/'native.json')==audit.verify(home,home)
    assert (home/'reviewed.json').exists(),'Review the five pages and register the actual plot hashes first'
    review=read(home/'reviewed.json')
    assert review['schema']=='schematic-visual-audit-v1' and review['status']=='PASS'
    assert all(digest(home/k)==v for k,v in review['source_plots'].items())
    products=['native.json','identity.json','checkpoint.json','erc.json','drc.json','connectivity.log']
    for name in products:
        (E/name).write_bytes((home/name).read_bytes())
    save(E/'pin-map.json',read(home/'identity.json')['components'])
    products.append('pin-map.json')
    for i,item in enumerate(review['sheets'],1):
        svg=(home/item['source']).read_text()
        target='sheet-'+str(i)+'.svg'
        assert item['full_page_render']==target and '<script'not in svg
        (E/target).write_text(re.sub(r'<title>.*?</title>',f'<title>T05-A sheet {i}</title>',svg,count=1))
        products.append(target)
    save(E/'schematic-visual-audit.json',review)
    products.append('schematic-visual-audit.json')
    locked()
    # The editor can create a separate lock for any sheet. Never write across one.
    assert not any(f.name.endswith('.lck')for f in OUT.iterdir())
    for k,checksum in candidate.items():
        f=OUT/k
        data=(home/k).read_bytes()
        assert sha256(data).hexdigest()==checksum
        f.parent.mkdir(exist_ok=True)
        if not f.exists() or digest(f)!=checksum:
            f.write_bytes(data)
    assert native(OUT)==candidate
    sources={str(p.relative_to(D)):digest(p)for p in sorted((D/'design').glob('*.py'))}
    save(RECORD,dict(revision='T05-A',files=candidate,evidence={k:digest(E/k)for k in products},
        design=sources,owner='Renegade electric development carrier',release=False,hardware_verified=False))
    check()


if __name__=='__main__':
    if sys.argv[1:]==['--check']:check()
    elif len(sys.argv)==3 and sys.argv[1]=='--issue':issue(Path(sys.argv[2]).resolve())
    else:raise SystemExit('Use --issue STAGING_FOLDER or --check')
