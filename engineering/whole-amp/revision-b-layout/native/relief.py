"""Test masked heat-spreading copper in temporary projects. Keep the saved B1 board intact."""
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from assemble import k,mm,stamp
from paths import cli,pcb,sha,E,read,dump


def check(path,rejected=False):
    fn=path.with_suffix('.json')
    cli('pcb','drc','--format','json','--refill-zones','--save-board','--all-track-errors',
         '--schematic-parity','-o',fn,path)
    q=read(fn)
    q.pop('date',None)
    print('relief.py',path.parent.name,[(x['type'],x['description']) for x in q['violations'][:3]],flush=True)
    assert not any(q[v] for v in ('ignored_checks','schematic_parity','unconnected_items'))
    if rejected:
        assert len(q['violations'])==4 and all(r['type']=='creepage' for r in q['violations'])
    else:assert not q['violations']
    assert sorted(q['included_severities'])==['error','warning']
    return q


def add(board,layer,name,clearance,box):
    net=board.FindNet('DR_CF')
    x0,y0,x1,y1=box
    border=[(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
    q=k.ZONE(board)
    q.SetLayer(layer)
    q.SetNet(net)
    q.SetZoneName('R22 '+name)
    q.SetUuid(stamp('main/thermal-test/'+name))
    q.SetLocalClearance(k.FromMM(clearance))
    q.SetMinThickness(k.FromMM(.4))
    q.SetPadConnection(k.ZONE_CONNECTION_FULL)
    q.SetIslandRemovalMode(k.ISLAND_REMOVAL_MODE_ALWAYS)
    q.Outline().NewOutline()
    for pt in border:q.Outline().Append(mm(pt))
    board.Add(q)
    return dict(name=name,layer=board.GetLayerName(layer),box=box,clearance=clearance)


def run(folder):
    src=pcb('main').resolve()
    prior=sha(src)
    assert prior==read(E/'main-native.json')['pcb_hash']
    versions={'wide':['front','back'],'buried':['inner'],'surface':['front','back'],'mixed':['front','back','inner']}
    trial={'inner':(k.In3_Cu,5.65,[230.5,51.25,239.6,59.8]),
          'front':(k.F_Cu,5.65,[229.5,52.5,237.15,59.]),
          'back':(k.B_Cu,5.65,[229.5,52.5,237.15,59.])}
    for label,layers in versions.items():
        board=k.LoadBoard(str(src))
        definitions=[]
        for name in layers:
            layer,spacing,box=trial[name]
            if label=='wide':spacing,box=8.15,[229.5,53.,241.,61.]
            definitions.append(add(board,layer,name,spacing,box))
        out=folder/('spread-'+label+'.kicad_pcb')
        with TemporaryDirectory(dir=folder) as path:
            work=Path(path)
            target=work/src.name
            for v in src.parent.iterdir():
                if v.suffix in ('.kicad_pro','.kicad_dru','.kicad_sch'):shutil.copyfile(v,work/v.name)
                if v.name in ('fp-lib-table','sym-lib-table'):
                    body=v.read_text().replace(chr(36)+'{KIPRJMOD}',str(src.parent))
                    (work/v.name).write_text(body)
            k.SaveBoard(str(target),board)
            report=check(target,label=='wide')
            assert sha(target.with_suffix('.kicad_dru'))==sha(src.with_suffix('.kicad_dru'))
            if label=='wide':
                dump(E/'spread-rejected.json',dict(script=sha(Path(__file__)),base=prior,pours=definitions,
                   trial=sha(target),report=report,hardware_verified=False,release=False))
                continue
            target.replace(out)
            dump(out.with_suffix('.json'),dict(reader=sha(Path(__file__)),base=prior,trial=sha(out),
                     source=src.name,version=label,pours=definitions,report=report,
                     rules=sha(src.with_suffix('.kicad_dru')),hardware_verified=False,release=False))
            print(label,out.name,sha(out),flush=True)
    assert sha(src)==prior


if __name__=='__main__':run(Path(sys.argv[1]))
