"""Create an isolated R21 and R22 cooling trial. Do not edit the reference board or its rules."""
from pathlib import Path
import sys
from relief import add as first_zone
from relief import k,mm,stamp,TemporaryDirectory,shutil,check,pcb,read,sha,dump


def add(board,layer,face):
    key='B_PRE'
    box=(230.75,91.,237.75,98.)
    x,y,w,h=box
    zone=k.ZONE(board)
    zone.SetLayer(layer)
    zone.SetNet(board.FindNet(key))
    zone.SetZoneName('R21 supply '+face)
    zone.SetUuid(stamp('main/thermal-test/r21/'+face))
    zone.SetLocalClearance(k.FromMM(8.15))
    zone.SetMinThickness(k.FromMM(.4))
    zone.SetPadConnection(k.ZONE_CONNECTION_FULL)
    zone.SetIslandRemovalMode(k.ISLAND_REMOVAL_MODE_ALWAYS)
    zone.Outline().NewOutline()
    for pt in [(x,y),(w,y),(w,h),(x,h)]:zone.Outline().Append(mm(pt))
    board.Add(zone)
    return dict(name=face,layer=board.GetLayerName(layer),box=box,clearance=8.15,net=key)


def run(folder):
    src=pcb('main').resolve()
    parent=folder/'spread-surface.kicad_pcb'
    rec=read(parent.with_suffix('.json'))
    assert rec['base']==sha(src) and rec['trial']==sha(parent)
    assert rec['reader']==sha(Path(__file__).with_name('relief.py'))
    board=k.LoadBoard(str(src))
    for q in rec['pours']:
        layer=board.GetLayerID(q['layer'])
        assert first_zone(board,layer,q['name'],q['clearance'],q['box'])==q
    data=[add(board,layer,key) for layer,key in ((k.F_Cu,'front'),(k.B_Cu,'back'))]
    with TemporaryDirectory(dir=folder) as p:
        target=Path(p)/src.name
        for v in src.parent.iterdir():
            if v.suffix in ('.kicad_pro','.kicad_dru','.kicad_sch'):shutil.copyfile(v,target.parent/v.name)
            if v.name in ('fp-lib-table','sym-lib-table'):
                (target.parent/v.name).write_text(v.read_text().replace(chr(36)+'{KIPRJMOD}',str(src.parent)))
        k.SaveBoard(str(target),board)
        try:
            report=check(target)
        except AssertionError:
            q=read(target.with_suffix('.json'))
            for which in ('ignored_checks','schematic_parity','unconnected_items','violations'):
                print(which,len(q[which]),str(q[which][:1])[:300],flush=True)
            raise
        assert sha(target.with_suffix('.kicad_dru'))==rec['rules']==sha(src.with_suffix('.kicad_dru'))
        trial=folder/'spread-pair.kicad_pcb'
        target.replace(trial)
        d=dict(reader=sha(Path(__file__)),base=rec['base'],surface=rec['trial'],trial=sha(trial),rules=rec['rules'],
               pours=data,report=report,source=src.name,version='pair',hardware_verified=False,release=False)
        dump(trial.with_suffix('.json'),d)
        print('pair_relief.py',d['trial'])
    assert sha(src)==rec['base']


if __name__=='__main__':run(Path(sys.argv[1]).resolve())
