"""Regenerate only an unchanged B1 board. Keep user edits and unrelated KiCad projects intact."""
from pathlib import Path
import sys
import shutil
from tempfile import TemporaryDirectory
import assemble
from assemble import IO,E,pcb,dump,read,k,sha
import rules
import copper
import stack
import planes
import legends


def commit(tag,board,receipt):
    target=pcb(tag)
    fp=E/(tag+'-native.json')
    if target.exists():
        assert fp.exists() and read(fp)['pcb_hash']==sha(target),'Resolve manual edits to '+str(target)
    if target.with_name('~'+target.name+'.lck').exists():
        raise RuntimeError('Close the B1 board before regeneration.')
    with TemporaryDirectory(dir=target.parent) as folder:
        scratch=Path(folder)/target.name
        k.SaveBoard(str(scratch),board)
        stack.record(scratch,board.GetCopperLayerCount())
        rules.generate(tag,scratch.parent)
        if receipt.get('planes'):
            planes.fill(scratch)
        reloaded=k.LoadBoard(str(scratch))
        assert len(reloaded.GetFootprints())==len(board.GetFootprints())
        receipt.update(footprints=len(reloaded.GetFootprints()),pcb_hash=sha(scratch),
           copper_items=len(reloaded.GetTracks()),layers=reloaded.GetCopperLayerCount(),
           source_hash=sha(E/(tag+'-source.json')),release=False)
        for ext in ['.kicad_dru','.kicad_pro','.kicad_pcb']:
            item=scratch.with_suffix(ext)
            receipt[ext]=sha(item)
            item.replace(target.with_suffix(ext))
    dump(fp,receipt)
    print('publish.py',tag,receipt['footprints'],'parts',receipt['copper_items'],'copper items',flush=True)


def publish(tag,work,seed,route):
    f=work/(tag+'-place-'+str(seed)+'.json') if seed else E/(tag+'-placement.json')
    selected=read(f)
    assert selected['tag']==tag and not selected['issues'],selected['issues']
    board,nets=assemble.build(tag,selected['origins'],work)
    receipt=dict(stage='placement',placed=sha(f))
    if route:
        path=work/(tag+'-'+route+'.json') if route!='saved' else E/(tag+'-routing.json')
        plan=read(path)
        assert 'trial_layers' not in plan['recipe'],"Rebuild the stack and routing job before publication"
        assert plan['tag']==tag and plan['placement']==sha(f)
        assert plan['source']==sha(E/(tag+'-source.json'))
        copper.add(board,tag,nets,plan)
        if not plan['missed']:
            cfg=read(IO/'datum.json')[tag]
            receipt['markings']=legends.apply(board,tag,cfg['outline'])
            receipt['planes']=planes.apply(board,nets,tag,plan['recipe'],cfg['outline'])
            receipt['rails']={**plan['recipe'].get('pours',{}),**plan['recipe'].get('flood',{})}
        receipt.update(stage='routed' if not plan['missed'] else 'routing',route=sha(path))
    commit(tag,board,receipt)
    if route and route!='saved':dump(E/(tag+'-routing.json'),plan)
    if seed:dump(E/(tag+'-placement.json'),selected)


if __name__=='__main__':
    for arg in sys.argv[2:]:
        loc,_,route=arg.partition('@')
        tag,_,seed=loc.partition(':')
        publish(tag,Path(sys.argv[1]),seed,route)
