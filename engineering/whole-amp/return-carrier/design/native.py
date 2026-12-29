"""KiCad 10 adapter. Run with KiCad Python, without rewriting process arguments."""
import sys,json
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
from parts import NAME,ROOT,LIB

B1=ROOT.parent/'revision-b-layout'
sys.path.insert(0,str(B1/'native'))
import assemble as engine
import shapes,stack
from assemble import k,mm,stamp
SUITE=Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints')
TAG='T05-A'


def loader(root):
    def load(key):
        lib,name=key.split(':')
        path=(root if lib==LIB else SUITE)/(lib+'.pretty')
        fp=k.FootprintLoad(str(path),name)
        if fp is None:raise ValueError(key)
        fp.SetFPIDAsString(key)
        return fp
    return load


def physical(folder):
    xml=ET.parse(folder/'request.xml')
    refs={q.get('ref'):q for q in xml.findall('components/comp')}
    pins={r:{}for r in refs}
    names={}
    proof=json.loads((folder/'identity.json').read_text())['components']
    assert set(proof)==set(refs)
    for item in xml.findall('nets/net'):
        name=item.get('name')
        short=name.split('/')[-1]
        assert short not in names
        names[short]=name
        for pin in item.findall('node'):
            r,n=pin.get('ref'),pin.get('pin')
            net=proof[r]['pins'][n]
            assert net==short or (not net and name.startswith('unconnected-'))
            pins[r][n]=(name,pin.get('pinfunction',''),pin.get('pintype','passive'))
    return refs,pins,names


def inspect(folder):
    comp,pins,names=physical(folder)
    homes={r:c.findtext('footprint')for r,c in comp.items()}
    with patch.object(shapes,'load_fp',loader(folder)):
        library={key:shapes.shape(key)for key in sorted(set(homes.values()))}
    for r in comp:
        assert {p[0]for p in library[homes[r]]['pads']if p[0]}==set(pins[r])
    book=dict(library=library,refs=homes,nets=names,pins=pins)
    (folder/'package-map.json').write_text(json.dumps(book,indent=1,ensure_ascii=False)+'\n')
    print('native.py',len(comp),'refs',len(library),'footprints',len(names),'named or isolated nodes')


def stackup(n):
    assert n==4
    return [('F.Cu','copper',.070),('dielectric 1','prepreg',.2),('In1.Cu','copper',.018),
        ('dielectric 2','core',1.024),('In2.Cu','copper',.018),('dielectric 3','prepreg',.2),('B.Cu','copper',.070)]


def build(folder):
    from place import place,edge
    from paths_t05 import route
    comp,pins,names=physical(folder)
    board=k.BOARD()
    board.SetCopperLayerCount(4)
    output=folder/(NAME+'.kicad_pcb')
    pose=place()
    with patch.object(engine,'load_fp',loader(folder)):
        nets=engine.populate(board,TAG,comp,pins,pose)
    for fp in board.GetFootprints():
        for item in comp[fp.GetReference()].findall('fields/field'):
            name=item.get('name')
            if fp.GetField(name) is None and not item.text:
                fp.SetField(name,'')
                fp.GetField(name).SetVisible(False)
    engine.edges(board,TAG,dict(outline=edge()))
    lookup={key:nets[name]for key,name in names.items()}
    route(board,lookup,folder)
    from nameplate import marks
    marks(board)
    assert k.SaveBoard(str(output),board)
    with patch.object(stack,'parameters',stackup):
        stack.record(output,4)
    # SaveBoard initializes a new project's defaults. Restore the electrical constraints last.
    import project
    project.create(folder)
    print('native.py',len(comp),'placed',len(board.GetTracks()),'items',len(board.Zones()),'zones')


if __name__=='__main__':
    home=Path(sys.argv[1]).resolve()
    assert ROOT.resolve()not in home.parents
    if sys.argv[2:] == ['--inspect']:inspect(home)
    else:build(home)
