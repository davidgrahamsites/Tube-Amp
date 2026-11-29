"""Bound an under-tray reservoir and auxiliary transformer in the existing tray coordinates."""
from itertools import combinations
import json
from pathlib import Path

MODULE=Path(__file__).resolve().parents[1]
REVIEW=MODULE/'review'


def study():
    tray=json.loads((MODULE.parent/'three-board-layout/chassis.json').read_text())
    width,depth,_=tray['outer_xyz']
    # All three solids are projected onto a common horizontal plane. Each
    # capacitor envelope includes the complete clamp, the terminal and guard.
    cans={'diameter_max':52,'overall_to_terminal_max':87.5,'V4_span_max':76,
          'lug_and_vent_space_trial':18,'typical_mass_kg':.220}
    x_centres=(310,393)
    front=8
    bottom=-80
    top=bottom+cans['V4_span_max']
    rear=front+cans['overall_to_terminal_max']+cans['lug_and_vent_space_trial']
    bounds={name:[x-38,front,bottom,x+38,rear,top] for x,name in zip(x_centres,('positive','negative'))}
    # Larger of the two Triad candidates. A rectangular outer bound includes
    # the circular toroid and the listed 3 mm added height for its hardware.
    bounds['transformer']=[173,12,-58,261,100,-4]
    assert bounds['transformer'][3]-bounds['transformer'][0]==88
    assert bounds['transformer'][5]-bounds['transformer'][2]==54
    for xmin,ymin,zmin,xmax,ymax,zmax in bounds.values():
        assert 0<xmin<xmax<width and 0<ymin<ymax<=depth-tray['rear_step']
        assert zmin<zmax<0
    separations={}
    for a,b in combinations(bounds,2):
        gap=max(bounds[a][0]-bounds[b][3],bounds[b][0]-bounds[a][3])
        assert gap>0
        separations[f'{a} to {b}']=gap
    report=dict(checkpoint='CB-139',coordinates=tray['frame'],bounds_xyzxyz_mm=bounds,
                can='ALS30A473KE040',clamp='KEMET V4 on a transverse bracket',can_dimensions_mm=cans,
                separation_X_mm=separations,component_projection_below_tray_mm=-bottom,
                combined_typical_can_and_100VA_transformer_mass_kg=1+2*cans['typical_mass_kg'],
                scope='Geometric arrangement of maximum rectangular envelopes only. Bounds exclude support frame and cover thickness, fasteners, transformer tails and wire bends. No cabinet, speaker, tube, hum, structural, guard or temperature qualification. No hole pattern.',
                sources=['https://search.kemet.com/download/specsheet/ALS30A473KE040',
                         'https://content.kemet.com/datasheets/KEM_A4048_MOUNTING_KITS.pdf',
                         'https://catalog.triadmagnetics.com/Asset/VPT30-3330.pdf'])
    (REVIEW/'reservoir-shelf.json').write_text(json.dumps(report,indent=2)+'\n')
    return bounds


def drawing(boxes):
    # Side-by-side plan and elevation in the same horizontal X scale.
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 550 342" role="img" aria-labelledby="title desc">',
         '<title id="title">Power-end reservoir and transformer clearance study</title>',
         '<desc id="desc">Two capacitors and one transformer sit below the tray. The proposed capacitor clamp envelope projects 80 millimetres below the tray.</desc>',
         '<style>text{font:10px sans-serif;fill:#182b3b}.head{font:bold 13px sans-serif}.body{stroke:#3d5858;fill:#e3f1ed}.xf{stroke:#536a88;fill:#e4edf7}.outline{fill:none;stroke:#21374a}</style>',
         '<rect width="550" height="342" fill="white"/>',
         '<text x="26" y="19" class="head">Plan from below · front at top</text>',
         '<path class="outline" d="M26 35h440v130H307v-15H185v15H26z"/>',
         '<text x="29" y="151">Audio end</text>']
    for key,(x,y,z,x1,y1,z1) in boxes.items():
        cls='xf' if key=='transformer' else 'body'
        out.append(f'<rect class="{cls}" x="{26+x}" y="{35+y}" width="{x1-x}" height="{y1-y}"/>')
        label={'transformer':'100 VA','positive':'+ bank','negative':'− bank'}[key]
        out.append(f'<text text-anchor="middle" x="{26+(x+x1)/2}" y="{35+(y+y1)/2}">{label}</text>')
    out+=['<text x="26" y="199" class="head">Front elevation · looking toward the rear cover</text>',
          '<path d="M26 221h440" class="outline"/><text x="29" y="217">Tray underside</text>']
    for key,(x,y,z,x1,y1,z1) in boxes.items():
        cls='xf' if key=='transformer' else 'body'
        out.append(f'<rect class="{cls}" x="{26+x}" y="{221-z1}" width="{x1-x}" height="{z1-z}"/>')
        if key!='transformer':
            out.append(f'<circle cx="{26+(x+x1)/2}" cy="{221-(z+z1)/2}" r="26" class="outline"/>')
    out+=['<path class="outline" d="M475 221h8m-4 0v80m-4 0h8"/>',
          '<text x="485" y="265">80 mm</text>',
          '<text x="26" y="327">Component envelopes only. Cabinet parts, brackets, cover and wiring are outside this check.</text></svg>']
    (REVIEW/'reservoir-shelf.svg').write_text('\n'.join(out)+'\n')


if __name__=='__main__':
    drawing(study())
