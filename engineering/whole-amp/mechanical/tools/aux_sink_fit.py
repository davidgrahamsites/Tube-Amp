"""CB-109. Screen upright catalogue profiles beside the existing PA recess."""
import json
from pathlib import Path

REVIEW = Path(__file__).resolve().parents[1]/'review'
# Width across the fins, vertical fin length and total projection, in millimetres.
PROFILES = {
    'SK 647 75 SA':(61,75,40), 'SK 406 50 SA':(63,50,25),
    'SK 508 75 SA':(100,75,25), 'SK 426 75 SA':(50.8,75,16.51),
    'SK 624 75 SA':(90,75,17)}
PAIRS = [('end','SK 647 75 SA','SK 406 50 SA'),
         ('rear','SK 508 75 SA','SK 426 75 SA'),
         ('rear','SK 624 75 SA','SK 426 75 SA')]


def calculate():
    fit=json.loads((REVIEW/'rear-cover-sink.json').read_text())
    p=fit['parameters']
    pocket=fit['direct_cover_on_check']['trial_recess_width_mm']
    wall=p['tray_wall']
    rear_width=(p['tray_width']-pocket)/2-wall
    cases=[]
    for depth in (p['tray_depth'],145):
        for face,primary,secondary in PAIRS:
            width=depth-2*wall if face=='end' else rear_width
            # Existing proposal only: Power ends at x=428 and y=100.
            bay=(p['tray_width']-wall-428) if face=='end' else (depth-wall-100)
            a,b=PROFILES[primary],PROFILES[secondary]
            cases.append(dict(outer_depth_mm=depth,face=face,U4_sink=primary,other_sink=secondary,
                usable_face_width_mm=width,face_width_remaining_mm=width-a[0]-b[0],
                face_height_remaining_mm=p['tray_height']-2*wall-max(a[1],b[1]),
                depth_to_board_edge_mm=bay,bare_U4_gap_mm=bay-a[2],
                U4_body_gap_mm=bay-a[2]-1.5-4.572,
                other_body_gap_mm=bay-b[2]-1.5-4.6,
                width_after_three_wafers_mm=b[0]-3*12))
    return dict(source_catalog='https://www.lafotelektronik.com/wp-content/uploads/2025/03/heatsinks.pdf',
        source_catalog_sha256='2bafeb6082f08144282aa543829ce595e37579e62ae38419dd7d8b2ec71a4e0a',
        catalog_printed_pages=['A49','A52','A53','A57','A59'],profiles_width_height_depth_mm=PROFILES,
        tray_width_mm=p['tray_width'],wall_mm=wall,tray_height_mm=p['tray_height'],
        centered_pocket_width_mm=pocket,results=cases)


if __name__=='__main__':
    (REVIEW/'aux-sink-fit.json').write_text(json.dumps(calculate(),indent=1)+'\n')
