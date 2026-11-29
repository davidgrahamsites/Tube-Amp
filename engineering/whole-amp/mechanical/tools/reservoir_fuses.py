"""Place two discrete fuse blocks below each existing reservoir-can envelope."""
from itertools import combinations
import json
from pathlib import Path

REVIEW=Path(__file__).resolve().parents[1]/'review'


def study():
    bank=json.loads((REVIEW/'reservoir-shelf.json').read_text())
    objects=bank['bounds_xyzxyz_mm']
    width, length, height = 19.89, 76.2, 31.75
    # Downward-facing open blocks need a metal carrier and an insulating guard.
    # The 6 mm gap is reserved for the carrier and its hardware.
    top=min(b[2] for b in objects.values())-6
    boxes={}
    for rail in ('positive','negative'):
        x0,y0,_,x1,y1,_=objects[rail]
        cx=(x0+x1)/2
        rear=y1-4
        for role,offset in [('charge',-13),('delivery',13)]:
            x=cx+offset
            boxes[rail+' '+role]=[x-width/2,rear-length,top-height,x+width/2,rear,top]
    def gap(a,b):
        return max(max(a[k]-b[k+3],b[k]-a[k+3]) for k in range(3))
    object_clearance=min(gap(b,o) for b in boxes.values() for o in objects.values())
    block_clearance=min(gap(a,b) for a,b in combinations(boxes.values(),2))
    assert object_clearance>=6 and block_clearance>6 and all(8<b[1]<b[4]<114 for b in boxes.values())
    return dict(checkpoint='CB-147',holder='Four Littelfuse L60030M-1SQ single-pole blocks',
                manufacturer_drawing='https://www.farnell.com/datasheets/199600.pdf',
                source_bank=bank['coordinates'],blocks_xyzxyz_mm=boxes,
                minimum_can_or_transformer_box_gap_mm=object_clearance,
                minimum_block_gap_mm=block_clearance,projection_below_tray_before_guard_mm=height-top,
                increase_over_CB139_mm=height-top-bank['component_projection_below_tray_mm'],
                scope='Independent under-can carrier trial. Includes four block bodies and a provisional 6 mm mounting allowance. Excludes guard thickness, wire bends, lug routing, fuse extraction, fastener loads, source-side insulation and cabinet, speaker and tube envelopes. No mounting holes released.')


if __name__=='__main__':
    (REVIEW/'reservoir-fuse-blocks.json').write_text(json.dumps(study(),indent=2)+'\n')
