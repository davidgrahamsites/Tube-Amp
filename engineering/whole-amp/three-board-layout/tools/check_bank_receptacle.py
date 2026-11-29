"""Compare TE insulated receptacle drawing 520116-K with the native tab positions.

The CB-142 receipt is history. This run writes the CB-144 trial receipt.
"""
from hashlib import sha256
import json
import pcbnew
from check_bank_interface import MODULE, SOURCE, TABS, box, gap

INCH = 25.4
WIDTH = .409 * INCH               # Maximum total width including carrier burrs.
THICKNESS = (.225 + .015) * INCH  # Wire-end nominal and title-block tolerance.
LENGTH = (.855 + .015) * INCH


def main():
    board = pcbnew.LoadBoard(str(SOURCE))
    import check_keyed_entry
    if check_keyed_entry.present(board):
        entry = check_keyed_entry.verify(board,SOURCE)
        report = dict(checkpoint=entry['checkpoint'],board_sha256=entry['pcb_sha256'],
                      variant=entry['variant'],headers=entry['headers'],hardware_verified=False)
        (MODULE/'review/keyed-plug-fit.json').write_text(json.dumps(report,indent=2)+'\n')
        print(entry['variant'])
        return
    footprints = {f.GetReference(): f for f in board.GetFootprints()}
    report = {}
    for ref in TABS:
        tab = footprints[ref]
        x, y = tab.GetPosition().x/1e6, tab.GetPosition().y/1e6
        degrees = tab.GetOrientationDegrees() % 180
        assert degrees in (0, 90)
        width, height = (WIDTH, THICKNESS) if degrees == 0 else (THICKNESS, WIDTH)
        body = [x-width/2, y-height/2, x+width/2, y+height/2]
        nearby = {}
        for name, other in footprints.items():
            if name == ref:
                continue
            bounds = box(other)
            dx = min(bounds[2], body[2]) - max(bounds[0], body[0])
            dy = min(bounds[3], body[3]) - max(bounds[1], body[1])
            if dx > 0 and dy > 0:
                nearby[name] = [round(dx, 4), round(dy, 4)]
        nearest = min((gap(body, box(f)), name) for name, f in footprints.items() if name != ref)
        report[ref] = dict(xy_box_mm=body, projected_overlap_xy_mm=nearby, nearest_gap_mm=nearest[0],
                           nearest_ref=nearest[1])
    result = dict(checkpoint='CB-144', board_sha256=sha256(SOURCE.read_bytes()).hexdigest(),
                  source='https://www.te.com/en/product-3-520116-2.html', drawing='TE 520116 revision K',
                  mpn='3-520116-2', maximum_width_thickness_length_mm=[WIDTH, THICKNESS, LENGTH],
                  present_courtyard_mm=[8.5, 5], locations=report,
                  scope='Maximum width and wire-end thickness projected as one centered rectangle. They occur at different heights. Blade eccentricity, adjacent body heights, withdrawal and wire bend remain open. Conflicts are plan-view flags, not proof of physical collision.')
    (MODULE/'review/trench-bank-receptacle-fit.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
