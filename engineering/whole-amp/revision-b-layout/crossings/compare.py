"""Recompute and index layer, crossover and component screens. The KiCad and LoopViz checks are separate."""
from platform import python_version
from pathlib import Path
import importlib.metadata
import json
import sys
import board
from board import read,L,HERE,digest
import button_path
import hops
import local
import reduce_layers
import placement
import wire
import corridor
import reference

OUT=HERE/'evidence/comparison.json'


def assemble(boards):
    sources=[Path(__file__),*[Path(m.__file__)for m in (board,board.spacing,button_path,hops,local,reduce_layers,placement,wire,corridor,reference)],
             L.parent/'revision-b/control/commands.py',corridor.PREFERENCES,corridor.LATCH,L/'evidence/b1-positions.csv',local.WET,local.COPPER,L/'heat/wet_cell.py']
    data={}
    for name,d in boards.items():
        sources.extend(d.files)
        data[name]=dict(**reduce_layers.compare(d),hops=hops.enumerate_hops(d))
    summary={str(x.relative_to(board.W)):digest(x)for x in sorted(sources)}
    identifier={k:importlib.metadata.version(k)for k in ('shapely','sexpdata')}
    rev=data['reverb']['hops'][0]
    assert rev['net']=='BIAS_E'
    return dict(inputs=summary,python=python_version(),packages=identifier,
           boards=data,reference=reference.inspect(boards['power'],button_path.VIA),via_option=button_path.check(boards['power']),
           corridor=corridor.check(boards,data),wire=wire.scan(boards,data),scan=placement.scan(boards,data),link=local.compare(boards,rev),sensitivity=local.electrical(boards['reverb']),
           method='Keep existing traces on retained layers fixed. Keep the retained planes free of new routes. Test single straight segments against existing tracks. No surviving segment has a placement or routing approval.',
           release=False,hardware_verified=False)


def calculate():
    boards={key:board.Board(key)for key in board.SOURCES}
    return boards,assemble(boards)


def run():
    _,data=calculate()
    if '--save' in sys.argv:
        OUT.write_text(json.dumps(data,sort_keys=True,indent=1,allow_nan=False,ensure_ascii=False)+'\n')
    assert data==read(OUT)
    for name,q in data['boards'].items():
        r=q['trials'][0]
        print(name,len(q['trials']),r['count'],len(r['nets']),r['overlap'],len(r['shorted_nets']))
    print('compare.py',sum(len(q['hops']) for q in data['boards'].values()),'nets with two vias')


if __name__=='__main__':run()
