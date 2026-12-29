"""Build the T05-H trial using KiCad Python and the verified G stack and board adapters."""
from pathlib import Path
from unittest.mock import patch
import sys
import plan_h as spec
from plan_h import RES,CAP,TAG,read,save,PCB,PRO
import native_g as g
from native_g import k,SEQUENCE,native,stack
import legends_g as titles


def components(folder,check):
    with patch.object(native.shapes,'load_fp',native.loader(folder)):
        extra={key:native.shapes.shape(key)for key in (RES,CAP)}
    save(folder/'additions.json',extra,check)
    drawings=spec.routes()
    saved=spec.placement(folder,drawings)
    assert all(q['closest_courtyard_mm']>.05 for q in saved.values())
    save(folder/'placement.json',saved,check)
    save(folder/'fine.json',drawings,check)
    save(folder/'both.json',dict(positions=drawings['positions']),check)
    return drawings


def generate(folder):
    assert folder.name=='carrier-h'and spec.HERE.parents[3]not in folder.parents
    assert read(folder/'electrical.json')['links']==608
    assert read(folder/'identity.json')==spec.identity()
    prefs=(folder/PRO).read_bytes()
    design=components(folder,False)
    board=k.BOARD()
    board.SetCopperLayerCount(8)
    title=board.GetTitleBlock()
    title.SetTitle('Renegade  /  U1B feedback comparison')
    title.SetRevision(TAG)
    title.SetDate('2026-12-27')
    title.SetComment(0,'HOLD   /   DO NOT ORDER, FABRICATE, CONNECT OR POWER')
    labels=[(text.replace('T05-G',TAG),x,y,h)for text,x,y,h in titles.CAPTIONS]
    with patch.object(g,'TAG',TAG),patch.object(g,'Layout',spec.shapes), \
            patch.object(titles,'Layout',spec.shapes),patch.object(titles,'CAPTIONS',labels):
        links=g.populate(board,folder,design)
        writer=g.Copper(board,links)
        writer.layers()
        for net,x,y,d,h in design['vias']:writer.via(net,x,y,d,h)
        for net,level,w,a,b in design['tracks']:writer.path(net,w,tuple(a),tuple(b),layer=SEQUENCE[level])
        titles.print_marks(board,folder)
    try:
        assert k.SaveBoard(str(folder/PCB),board)
        stack.record(folder/PCB,8)
    finally:(folder/PRO).write_bytes(prefs)
    print('native_h.py',len(board.GetFootprints()),len(design['tracks']),len(design['vias']))


if __name__=='__main__':
    assert __debug__
    generate(Path(sys.argv[1]).resolve())
