"""Exercise the Reverb rules with native KiCad DRC and disposable board copies."""
from collections import Counter
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

import pcbnew as k
from check_layout import BOARDS, CLI, MODULE, digest
from reverb_routing import RECOVERED_PORT
from place import frame, vec

DRY = (RECOVERED_PORT, 'MIX_OUT', 'IN_AC')
WET = ('WET_AC','WET_Z_JOIN')
SURFACE = 'CB126 dry surface'


def drc(board):
    report = board.with_suffix('.json')
    subprocess.run([CLI, 'pcb', 'drc', '--format', 'json', '--severity-all', '--all-track-errors',
                    '-o', str(report), str(board)], check=True, stdout=subprocess.DEVNULL)
    return json.loads(report.read_text())


def track(board, name, y):
    item = k.PCB_TRACK(board)
    item.SetLayer(k.F_Cu)
    item.SetNet(board.FindNet(name))
    item.SetWidth(300000)
    item.SetStart(vec(159,y))
    item.SetEnd(vec(162,y))
    board.Add(item)
    return item.m_Uuid.AsString()


def inject_tracks(source, target):
    found = {}
    for net in (*DRY,*WET):
        board = k.LoadBoard(str(source))
        frame(board,150,35,22,22,k.Edge_Cuts)
        dry = net in DRY
        rule = 'CB124 Tube dry' if dry else {'WET_AC': 'CB126 wet mix clearance',
                                              'WET_Z_JOIN': 'CB124 Protected wet'}[net]
        ids = {track(board, net, 44), track(board, 'GND', 44+(1.30 if dry else .70))}
        k.SaveBoard(str(target),board)
        hits = [v['description'] for v in drc(target)['violations']
                if v['type']=='clearance' and ids=={i['uuid'] for i in v['items']}]
        assert hits and all(rule in text for text in hits), (net,hits)
        found[net] = hits[0]
    return found


def surface_coupon(target):
    board = k.BOARD()
    frame(board,0,0,116,72,k.Edge_Cuts)
    fp = k.FOOTPRINT(board)
    fp.SetReference('JTEST')
    board.Add(fp)
    nets = {}
    cells = []
    for dry in DRY:
        cells.extend((dry,other,3.2,True) for other in ('GND','+15V','WET_AC',None))
        cells.append((dry,'GND',4.3,False))
    cells.extend((wet,'GND',3.2,False) for wet in WET)
    expected = {}
    for n,(first,second,gap,should_trip) in enumerate(cells):
        ids = []
        for i,name in enumerate((first,second)):
            pad = k.PAD(fp)
            pad.SetAttribute(k.PAD_ATTRIB_PTH)
            pad.SetNumber(str(2*n+i+1))
            pad.SetShape(k.PAD_SHAPE_CIRCLE)
            pad.SetSize(vec(1.6,1.6))
            pad.SetDrillSize(vec(.8,.8))
            pad.SetLayerSet(pad.PTHMask())
            pad.SetPosition(vec(6+22*(n%5)+(gap+1.6)*i,8+18*(n//5)))
            if name:
                if name not in nets:
                    nets[name] = k.NETINFO_ITEM(board,name)
                    board.Add(nets[name])
                pad.SetNet(nets[name])
            fp.Add(pad)
            ids.append(pad.m_Uuid.AsString())
        expected[frozenset(ids)] = (first,second,gap,should_trip)
    k.SaveBoard(str(target),board)
    seen = set()
    for v in drc(target)['violations']:
        if v['type'] != 'creepage':
            continue
        ids = frozenset(i['uuid'] for i in v['items'])
        assert ids in expected and expected[ids][-1] and SURFACE in v['description'],v
        assert 'actual 3.2000 mm' in v['description'],v
        seen.add(ids)
    missing = [cell for ids,cell in expected.items() if cell[-1] and ids not in seen]
    assert not missing, missing
    return [{'nets':[a,b], 'nominal_gap_mm':gap, 'surface_rule_detected':ids in seen}
            for ids,(a,b,gap,_) in expected.items()]


def wider_screen(target, rules, dry_line):
    # The first finding at this deliberately wider threshold locates the limiting geometry.
    target.with_suffix('.kicad_dru').write_text(rules.replace(dry_line,dry_line.replace('4.0mm','5.5mm')))
    native = drc(target)
    assert not native['unconnected_items']
    assert all(v['type']=='creepage' and SURFACE in v['description'] for v in native['violations'])
    paths = [{'gap_mm':float(re.search(r'actual ([0-9.]+) mm',v['description'])[1]),'items':v['items']}
             for v in native['violations']]
    return min(paths,key=lambda x:x['gap_mm']) if paths else {'at_least_mm':5.5}


def historic_four_net_test(target, rules):
    # Earlier unprotected stress screen also classified WET_AC as a dry-domain net.
    extra = "A.NetName == 'WET_AC' || B.NetName == 'WET_AC' || "
    updated = [line.replace("A.NetName == 'IN_AC'",extra+"A.NetName == 'IN_AC'")
               if 'CB124 Tube dry' in line or SURFACE in line else line for line in rules.splitlines()]
    target.with_suffix('.kicad_dru').write_text('\n'.join(updated)+'\n')
    native = drc(target)
    counts = Counter(v['type'] for v in native['violations'])
    assert set(counts) <= {'creepage','clearance'} and not native['unconnected_items']
    assert all(any('[WET_AC]' in i['description'] for i in v['items']) for v in native['violations'])
    return {'extra_net':'WET_AC', 'reports':dict(counts), 'clear':not counts,
            'findings': [{'description':v['description'], 'items':v['items']} for v in native['violations']]}


def control():
    source = BOARDS/'Renegade_Reverb.kicad_pcb'
    before = digest(source)
    rules = source.with_suffix('.kicad_dru').read_text()
    dry_line, = [line for line in rules.splitlines() if SURFACE in line]
    assert '(constraint creepage (min 4.0mm))' in dry_line
    with tempfile.TemporaryDirectory(prefix='renegade-spacing-') as directory:
        folder = Path(directory)
        target = folder/source.name
        for ext in ('.kicad_pcb','.kicad_pro','.kicad_dru'):
            shutil.copyfile(source.with_suffix(ext),target.with_suffix(ext))
        (folder/'fp-lib-table').write_text((BOARDS/'fp-lib-table').read_text().replace('${KIPRJMOD}',str(BOARDS)))
        native = drc(target)
        assert not native['violations'] and not native['unconnected_items']
        found = inject_tracks(source,target)
        coupons = surface_coupon(target)
        shutil.copyfile(source,target)
        nearest = wider_screen(target,rules,dry_line)
        historic = historic_four_net_test(target,rules)
    assert before==digest(source)
    return {'board_sha256':before,'deliberate_close_tracks_detected':found,
            'surface_comparison':{'required_mm':4.0,'in_active_board_rules':True,'reports':0,
                                  'clear':True,'limiting_surface_path':nearest,'coupon':coupons},
            'historic_four_net_screen':historic}


if __name__=='__main__':
    (MODULE/'review/reverb-spacing-controls.json').write_text(json.dumps(control(),indent=2)+'\n')
