"""Screen the raw send on disposable Main board copies, before choosing a relay layout."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import pcbnew as k
from check_layout import BOARDS, CLI, MODULE
from legends import position
import main_selector

NAME = 'Renegade_Main'
SIGNALS = ['FX_SEND', 'CLEAN_OUT', 'DIRTY_OUT', 'DR_TREBLE_W', 'Net-(R901-Pad2)', 'Net-(R902-Pad2)']


def point(x, y):
    return k.VECTOR2I(k.FromMM(x), k.FromMM(y))


def rounded_slot(board, x, y, width, length):
    radius = width / 2
    half_straight = length / 2 - radius
    left_top, left_bottom = point(x-radius, y-half_straight), point(x-radius, y+half_straight)
    right_top, right_bottom = point(x+radius, y-half_straight), point(x+radius, y+half_straight)
    for start, end, middle in [(left_top, left_bottom, None), (left_bottom, right_bottom, point(x, y+length/2)),
                               (right_bottom, right_top, None), (right_top, left_top, point(x, y-length/2))]:
        shape = k.PCB_SHAPE(board)
        shape.SetLayer(k.Edge_Cuts)
        shape.SetWidth(k.FromMM(.05))
        if middle is None:
            shape.SetShape(k.SHAPE_T_SEGMENT)
            shape.SetStart(start)
            shape.SetEnd(end)
        else:
            shape.SetShape(k.SHAPE_T_ARC)
            shape.SetArcGeometry(start, middle, end)
        board.Add(shape)


def screen(directory, board_path):
    report = directory / 'drc.json'
    subprocess.run([CLI, 'pcb', 'drc', '--all-track-errors', '--severity-all', '--format', 'json',
                    '-o', str(report), str(board_path)], check=True, stdout=subprocess.DEVNULL)
    data = json.loads(report.read_text())
    findings = data['violations']
    return dict(unconnected=len(data['unconnected_items']), counts=dict(sorted(Counter(v['type'] for v in findings).items())),
                findings=[dict(kind=v['type'], detail=v['description'], items=[i['description'] for i in v['items']])
                          for v in findings if v['type'] != 'missing_courtyard'])


def run():
    source = BOARDS / (NAME + '.kicad_pcb')
    # This screen moves parts of the single-divider board. It has no meaning on the buffered selector.
    assert not main_selector.present(k.LoadBoard(str(source))), 'CB-132 needs the single-divider Main board. Set RENEGADE_LAYOUT to a checkout that holds it.'
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        board_path = directory / source.name
        shutil.copyfile(source, board_path)
        shutil.copy(BOARDS / (NAME + '.kicad_pro'), directory)
        library = (BOARDS / 'fp-lib-table').read_text().replace('${KIPRJMOD}', str(BOARDS))
        (directory / 'fp-lib-table').write_text(library)
        rules = (BOARDS / (NAME + '.kicad_dru')).read_text()
        match = ' || '.join(f"{side}.NetName == '{net}'" for net in SIGNALS for side in 'AB')
        precedence = rules.index('(rule "HV functional copper spacing"')
        extra = ''
        for surface, minimum in [('creepage', 4), ('clearance', 2.5)]:
            extra += f'\n(rule "Raw send {surface}" (condition "{match}") (constraint {surface} (min {minimum}mm)))\n'
        (directory / (NAME + '.kicad_dru')).write_text(rules[:precedence] + extra + rules[precedence:])
        original = screen(directory, board_path)
        board = k.LoadBoard(str(board_path))
        locations = {'JM031': (12.5, 101), 'JM015': (54.5, 88), 'R43': (42, 16)}
        resistor = board.FindFootprintByReference('R43')
        resistor.SetOrientationDegrees(resistor.GetOrientationDegrees() + 180)
        for ref, xy in locations.items():
            board.FindFootprintByReference(ref).SetPosition(point(*xy))
        centres = [(10.165, 14.6), (5.085, 14.6)]
        for x, y in centres:
            rounded_slot(board, x, y, 1.1, 5.1)
        position(board, 158, 107)
        k.SaveBoard(str(board_path), board)
        candidate = screen(directory, board_path)
    return dict(checkpoint='CB-132 investigation', source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                nets=SIGNALS, air_mm=2.5, board_surface_mm=4, existing_board=original, trial=candidate,
                trial_positions_mm=locations, R43_rotation_change_deg=180, slot_centres_mm=centres,
                slot_width_mm=1.1, slot_length_mm=5.1, candidate_adopted=False, fabrication_release=False)


if __name__ == '__main__':
    results = run()
    (MODULE / 'review/send-spacing-trial.json').write_text(json.dumps(results, indent=2)+'\n')
    for variant in ('existing_board', 'trial'):
        print(variant, results[variant]['counts'])
