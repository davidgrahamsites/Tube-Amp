"""Package the F net identities, real silkscreen and terminal resistance results for offline review."""
from pathlib import Path
from unittest.mock import patch
import json,sys
import numpy as np
import fields_f as f
from fields_f import E,sha,read,m,tc
import vectors


def paths(contacts,partial):
    paths={}
    for mode in ('nominal','thin'):
        groups=read(E/f'signal-{mode}.json')
        assert groups['board']==sha(m.BOARD)
        rows=groups['groups']
        j=read(E/'junctions.json')
        assert j['board']==sha(m.BOARD)
        test,=[r for r in j['rows']if r['mode']==mode and r['pitch_mm']==.035]
        for suffix in 'PN':rows['LO_'+suffix]=test['legs'][suffix]['junction']
        if not partial:
            for plane,names in m.LABELS.items():
                data=read(E/f'rail-{plane}-{mode}-80.json')
                assert data['board']==sha(m.BOARD)
                row=data['groups'][plane]
                assert [row['anchor'],*row['sinks']]==names
                rows[plane]=row
        for key,group in rows.items():
            first,others=group['anchor'],group['sinks']
            pins=[p for x in [first,*others] for p in x.split('+')]
            assert set(pins)<=set(contacts[key]) and len(pins)==len(set(pins))
            active=paths.setdefault(key,[first,others])
            assert [first,others]==active[:2]
            values=np.diag(group['terminal_ohm'])*1000
            assert len(values)==len(others) and np.min(values)>0 and np.isfinite(values).all()
            active.append(np.round(values,7).tolist())
    assert set(contacts)-set(paths)==(set(m.LABELS) if partial else set())
    assert all(len(v)==4 for v in paths.values())
    return paths


def bundle(kicad,partial):
    with m.native():
        board=f.copper()
        assert board['board']==read(m.PROOF/'geometry.json')['board_sha256']
        _,_,members=m.build(False)
        groups={k:sorted(v)for k,v in members.items()}
        assert len(groups)==34 and sum(map(len,groups.values()))==152
        status=paths(groups,partial)
        with patch.object(vectors,'BOARD',m.BOARD):
            marks=[vectors.ink(kicad,k)for k in 'FB']
        board.update(revision='T05-F',contacts=groups,paths=status,legend=marks,selected='R1_TOP')
    return 'window.T05_BOARD='+json.dumps(board,allow_nan=False,ensure_ascii=False,separators=(',',':'))+';\n'


if __name__=='__main__':
    assert __debug__
    out=E/'board-view.js'
    doc=bundle(sys.argv[1],'--signals' in sys.argv)
    if '--check'not in sys.argv:out.write_text(doc)
    assert doc==out.read_text()
    print('board_view_f.py',sha(m.BOARD)[:12],sha(out)[:12])
