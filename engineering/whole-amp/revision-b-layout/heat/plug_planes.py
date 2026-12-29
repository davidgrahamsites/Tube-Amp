"""Read filled zone areas on the J1109 trial using KiCad. No board writes."""
from pathlib import Path
import sys
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/'native'))
from validate import k,read,sha,E,dump,copper


def survey(file,destination):
    here=BASE/'mating'
    changes=read(here/'factory/layout.json')
    record=read(here/'evidence/checks.json')
    assert sha(file)==record['audit']['board_hash']
    cache=(Path.home()/'Library/Caches/RenegadeEngineering/current').resolve()
    assert all(q.resolve().is_relative_to(cache)for q in (file,destination))
    board=k.LoadBoard(str(file))
    paths=read(E/'power-routing.json')
    removed=set(changes['remove_track_indices'])
    paths['tracks']=[q for i,q in enumerate(paths['tracks']) if i not in removed]+changes['tracks']
    updated=copper(board,paths)
    keep=lambda rows:[(x['layer'],x['name']) for x in rows['planes']]
    assert keep(updated)==keep(read(E/'power-audit.json'))
    dump(destination,dict(**updated,pcb_hash=sha(file)))


if __name__=='__main__':survey(*map(Path,sys.argv[1:]))
