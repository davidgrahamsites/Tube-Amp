"""Test the saved functional rules and compare surface paths on disposable KiCad boards."""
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
    item.SetStart(k.VECTOR2I(79000000, round(y*1e6)))
    item.SetEnd(k.VECTOR2I(82000000, round(y*1e6)))
    board.Add(item)
    return item.m_Uuid.AsString()


def control():
    source = BOARDS/'Renegade_Reverb.kicad_pcb'
    before = digest(source)
    dry_nets = (RECOVERED_PORT, 'MIX_OUT', 'IN_AC')
    result = {}
    with tempfile.TemporaryDirectory(prefix='renegade-spacing-') as directory:
        folder = Path(directory)
        target = folder/source.name
        for ext in ('.kicad_pcb','.kicad_pro','.kicad_dru'):
            shutil.copyfile(source.with_suffix(ext),target.with_suffix(ext))
        (folder/'fp-lib-table').write_text((BOARDS/'fp-lib-table').read_text().replace('${KIPRJMOD}',str(BOARDS)))
        for net in (*dry_nets, 'WET_AC','WET_Z_JOIN'):
            board = k.LoadBoard(str(source))
            dry = net in dry_nets
            rule = 'CB124 Tube dry' if dry else 'CB124 Protected wet'
            ids = {track(board, net, 44), track(board, 'GND', 44+(1.30 if dry else .70))}
            k.SaveBoard(str(target),board)
            hits = [v['description'] for v in drc(target)['violations']
                    if v['type']=='clearance' and ids=={i['uuid'] for i in v['items']}]
            assert hits and all(rule in description for description in hits), (net,hits)
            result[net] = hits[0]

        shutil.copyfile(source,target)
        expr = ' || '.join(f"{side}.NetName == '{net}'" for net in dry_nets for side in 'AB')
        with target.with_suffix('.kicad_dru').open('a') as fp:
            fp.write(f'\n(rule "CB125 dry surface comparison" (condition "{expr}") (constraint creepage (min 4.0mm)))\n')
        surface = drc(target)
        assert not surface['unconnected_items']
        findings = []
        for v in surface['violations']:
            assert v['type']=='creepage' and 'CB125 dry surface comparison' in v['description'],v
            findings.append({'gap_mm':float(re.search(r'actual ([0-9.]+) mm',v['description'])[1]),
                             'items':v['items']})
        # Check that the engine enforces the surface rule even if a future layout clears it.
        board = k.BOARD()
        frame(board,0,0,20,20,k.Edge_Cuts)
        footprint = k.FOOTPRINT(board)
        footprint.SetReference('JTEST')
        board.Add(footprint)
        ids = set()
        for index, name in enumerate((RECOVERED_PORT,'GND')):
            net = k.NETINFO_ITEM(board,name)
            board.Add(net)
            pad = k.PAD(footprint)
            pad.SetNumber(str(index+1))
            pad.SetAttribute(k.PAD_ATTRIB_PTH)
            pad.SetShape(k.PAD_SHAPE_CIRCLE)
            pad.SetSize(vec(1.6,1.6))
            pad.SetDrillSize(vec(.8,.8))
            pad.SetLayerSet(pad.PTHMask())
            pad.SetPosition(vec(6+4.8*index,10))
            pad.SetNet(net)
            footprint.Add(pad)
            ids.add(pad.m_Uuid.AsString())
        k.SaveBoard(str(target),board)
        matched = [v for v in drc(target)['violations']
                   if v['type']=='creepage' and ids=={i['uuid'] for i in v['items']}]
        assert matched and all('3.2000 mm' in v['description'] for v in matched),matched
    assert before==digest(source)
    return {'board_sha256':before,'deliberate_close_tracks_detected':result,
            'surface_comparison':{'required_mm':4.0,'deliberate_fault_detected':True,
                                  'reports':len(findings),'clear':not findings,
                                  'findings':sorted(findings,key=lambda v:v['gap_mm'])}}


if __name__=='__main__':
    (MODULE/'review/reverb-spacing-controls.json').write_text(json.dumps(control(),indent=2)+'\n')
