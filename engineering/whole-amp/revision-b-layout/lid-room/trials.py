"""Keep compact data from rejected private drawings. Remove only identified generated stages."""
from panel import *
def compact(folder):
    assert folder.parent==L and folder.name.startswith('.panel-') and folder.resolve()==folder
    assert all(not p.is_symlink()for p in folder.rglob('*'))
    native=source()
    for rel,v in native.items():
        if rel not in [str(NATIVE),LIB,SCH]:assert sha(folder/rel)==v
    d=read(folder/'drc.json')
    e=read(folder/'erc.json')
    active=d['violations']+d['unconnected_items']+d['schematic_parity']
    erc=[r for q in e['sheets']for r in q['violations']]
    assert len(e['sheets'])==19 and d['kicad_version']==e['kicad_version']=='10.0.6'
    rec=dict(name=folder.name[7:],pcb=sha(folder/NATIVE),base=sha(BASE),counts=Counter(v['type']for v in active+erc),
        layout=d['violations'],open=d['unconnected_items'],parity=d['schematic_parity'],schematic=erc,**HOLD)
    dest=E/(folder.name[7:]+'.json')
    if dest.exists():assert read(dest)==rec
    else:dest.write_text(json.dumps(rec,indent=1,sort_keys=True)+'\n')
    print(dest.name,rec['counts'])
    if active or erc:
        assert read(dest)==rec
        assert {p.name for p in folder.iterdir()}=={'main','library','drc.json','drc.log','erc.json','erc.log'}
        assert not set(str(p.relative_to(folder))for p in folder.rglob('*')if p.is_file() and p.parent!=folder)-set(native)-{'main/Main_B.kicad_prl'}
        shutil.rmtree(folder)


if __name__=='__main__':
    assert __debug__
    for name in sys.argv[1:]:compact(L/('.panel-'+name))
