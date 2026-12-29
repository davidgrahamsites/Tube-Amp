"""Bind dimensions to the installed B1 boards and original measurement sources."""
from pathlib import Path
from hashlib import sha256
import json

HERE=Path(__file__).resolve().parent
W=HERE.parents[1]
B=W/'revision-b-layout'
E=HERE/'evidence'
REV=W/'revision-b'
F=REV/'sequence-protection/start-slew/supervisor/duplex/guard/fit/placement'
FILES={
    'supply': F.parent/'evidence/fit.json',
    'cabinet': HERE.parent/'fit-register.json',
    'old_lower': F/'evidence/check.json',
    'power_before': B/'installed-heat/evidence/power-geometry.json',
    'power_now': B/'installed-heat/evidence/revised-geometry.json',
    'power': B/'power-fit/evidence/mechanical.json',
    'main': B/'panel-space/evidence/mating.json',
    'tails': REV/'evidence/panel-tails.json',
    'panels': REV/'evidence/panel-fit.json',
    'mxh': B/'fit/vent/evidence/checks.json',
    'tray': B/'board-fit/review.json',
    'selector': W/'simulation/mains-selector-part.json',
    'fit': B/'fit/trial.json',
    'carrier': W/'return-carrier/revision-k/evidence/geometry.json',
    'parts': E/'parts.json',
    'profiles': B/'build-review/evidence/profiles.json',
    'chassis': W/'three-board-layout/chassis.json',
    'section': B/'board-fit/section.json',
    'plug': B/'board-fit/inputs.json'
}


def read(p):
    return json.loads(p.read_bytes())


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def inputs():
    out={k:read(p) for k,p in FILES.items()}
    for key,stem in [('main','Main_B'), ('power','PowerControl_B'), ('reverb','Reverb_B')]:
        board=B/'mated-review'/key/(stem+'.kicad_pcb')
        assert digest(board)==out['profiles'][key]['hash']==out['parts'][key]['board']
    assert out['main']['board']==out['profiles']['main']['hash']
    # The route correction kept the 215 footprints and pads in place.
    assert out['power']['candidate']==out['power_before']['pcb_hash']
    assert out['power_now']['pcb_hash']==out['profiles']['power']['hash']
    assert out['power_before']['parts']==out['power_now']['parts']
    assert len(out['power_now']['parts'])==215
    for ref,body in out['power_now']['parts'].items():
        assert max(abs(x-y) for x,y in zip(body['origin'],out['parts']['power']['parts'][ref]['origin'])) < .00001,ref
    assert out['carrier']['board_sha256']==out['parts']['T05']['board']==digest(
        W/'return-carrier/revision-k/board/T05_Return.kicad_pcb')
    m=out['cabinet']['cabinet']['user_measurements']
    w=m['A_front_clear_width_mm']
    assert w==m['A_rear_clear_width_mm']==467
    out['size']=[w,m['upper_cover_installed_AB']['distance_mm'],
                 m['P3_obstruction_report']['P3_inside_height_mm']]
    assert out['size']==[467,155,383]
    assert m['S1_aperture']['diameter_mm']==270
    assert m['P1_clear_opening_width_range_mm']==[307,308] and m['P2_clear_opening_mm']==53
    return out
