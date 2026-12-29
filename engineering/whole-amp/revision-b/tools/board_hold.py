"""Check the dated reports and prevent an incomplete board set from being marked ready."""
from pathlib import Path
import json
import sys

import baseline as b


def read(f):
    return json.loads(f.read_text())


def blocked(row):
    return ([name for name in ('open_items','parity_warnings','board_warnings','missing_paths')
             if row[name]]+([] if row['paired'] else ['missing_pair']))


def evaluate():
    b.verify()
    drc=b.REVIEW/'evidence/native.json'
    paths=b.REVIEW/'evidence/loops.json'
    ref=read(b.TARGET)['files']
    native=read(drc)
    loops=read(paths)['boards']
    assert native['sources_unchanged'] and len(native['boards'])==len(loops)==3
    rows=[]
    for name,p in loops.items():
        key='Renegade_'+name
        a=native['boards'][key]
        board=f'engineering/whole-amp/three-board-layout/boards/{key}.kicad_pcb'
        assert p['sha256']==ref[board]==native['inputs'][board]
        assert not a['ignored_rules'] and not a['drc_exclusions']
        for group in ('violations','unconnected_items','schematic_parity'):
            assert sum(a[group]['types'].values())==a[group]['total']
        missing=[pair for pair,v in p['routes_mm'].items() if v is None]
        row=dict(name=name,board=board,sha256=p['sha256'],paired=a['paired'],
             open_items=a['unconnected_items']['total'],board_warnings=a['violations']['total'],
             parity_warnings=a['schematic_parity']['total'],parity_detail=a['schematic_parity']['types'],
             missing_paths=len(missing),paths_checked=len(p['routes_mm']),missing=missing)
        row['hold']=blocked(row)
        assert row['hold']
        rows.append(row)
        print(name, row['open_items'],row['board_warnings'],row['parity_warnings'],row['missing_paths'],row['hold'])
    totals={key:sum(q[key] for q in rows) for key in ('open_items','parity_warnings','board_warnings','missing_paths','paths_checked')}
    assert list(totals.values())==[171,319,62,22,82]
    base={name:0 for name in ('open_items','parity_warnings','board_warnings','missing_paths')}
    assert blocked(dict(base,paired=False))==['missing_pair']
    assert not blocked(dict(base,paired=True))
    for key in base:
        assert blocked(dict(base,paired=True,**{key:1}))==[key]
    return dict(status='HOLD',layout_authorized=False,fabrication_authorized=False,
        purpose='Read the frozen drafts only. This check cannot authorize a release.',
        kicad=native['kicad'],inputs={p.name:b.digest(p) for p in (drc,paths,b.TARGET)},
        totals=totals,boards=rows)


def main():
    data=evaluate()
    (b.REV/'evidence/board-hold.json').write_text(json.dumps(data,indent=2)+'\n')
    if '--require-release' in sys.argv:
        print('HOLD. These archived drafts have no manufacturing authorization. Check B1 separately.')
        return 2
    print('Recorded the hold on all three drafts.')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
