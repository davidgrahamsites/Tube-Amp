"""Build and reopen the CB-273 conservative speaker and lower assembly bounds in FreeCAD."""
import json
from pathlib import Path

import FreeCAD as App
import Part

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'review'
reg = json.loads((ROOT/'fit-register.json').read_text())
projection = json.loads((OUT/'floor-transformer.json').read_text())
trial = reg['floor_transformer_trial']
depth = trial['depth_trial']
speaker = reg['speaker_reference']
tank = reg['tank_received']['mechanical_measurements']
layout = next(r for r in projection['rows'] if r['transformer']['side']=='left' and r['across']=='A')
pt = layout['transformer']
cx,cz,radius = projection['speaker_circle_x_z_radius_mm']
basket_depth = depth['reference_basket_depth_including_gasket_mm']
magnet_depth = depth['reference_magnet_depth_mm']
assert basket_depth+magnet_depth==speaker['depth_mm']
right = projection['rear_drawing_width_mm']-trial['offset_from_side_mm']
front = depth['front_offset_mm']
base = trial['tank_base_above_drawing_bottom_mm']
height = tank['T3_max_height_mm']
length = tank['T1_max_length_mm']
width = tank['T2_max_width_mm']
strip = depth['trial_plug_and_bend_strip_mm']

doc = App.newDocument('LowerCabinetBounds')
doc.Comment = 'Drawing-datum trial. Tank flat, long axis front-to-back. Physical installation unverified.'
objects = []


def box(name,x,y,z,span,deep,high):
    obj = doc.addObject('Part::Box',name)
    obj.Length,obj.Width,obj.Height = span,deep,high
    obj.Placement = App.Placement(App.Vector(x,y,z),App.Rotation())
    objects.append(obj)
    return obj


def cylinder(name,y,r,deep):
    obj = doc.addObject('Part::Cylinder',name)
    obj.Radius,obj.Height = r,deep
    obj.Placement = App.Placement(App.Vector(cx,y,cz),App.Rotation(App.Vector(1,0,0),-90))
    objects.append(obj)
    return obj


basket = cylinder('ReferenceBasketEnvelope',0,radius,basket_depth)
magnet = cylinder('ReferenceMagnet',basket_depth,speaker['magnet_diameter_mm']/2,magnet_depth)
transformer = box('MainsTransformerBody',pt['left_mm'],front,pt['base_mm'],pt['width_mm'],
                  layout['transformer_depth_mm'],pt['height_mm'])
pan = box('TankUnplugged',right-width,front,base,width,length,height)
cables = box('TrialPlugAndBendReserve',right-width-strip,front,base,strip,length,height)
doc.recompute()
obstacles = (basket.Shape,magnet.Shape)
def distance(shape):
    return min(shape.distToShape(other)[0] for other in obstacles)

gaps = {obj.Name:distance(obj.Shape) for obj in (transformer,pan,cables)}
assert abs(gaps[transformer.Name]-pt['signed_gap_to_speaker_projection_mm'])<1e-5
# With the long tank axis across the cabinet the sockets face along depth.
old_tank = Part.makeBox(length,width,height,App.Vector(right-length,front,base))
original_gap = distance(old_tank)
assert abs(original_gap-layout['tank']['signed_gap_to_speaker_projection_mm'])<1e-5
assert all(obj.Shape.isValid() for obj in objects)
assert all(obj.Shape.common(other).Volume<1e-7 for obj in (transformer,pan,cables) for other in obstacles)
App.ParamGet('User parameter:BaseApp/Preferences/Document').SetInt('CountBackupFiles',0)
editable = OUT/'floor-transformer.FCStd'
step = OUT/'floor-transformer.step'
doc.saveAs(str(editable))
Part.export(objects,str(step))
expected = sorted(round(obj.Shape.Volume,4) for obj in objects)
App.closeDocument(doc.Name)
opened = App.openDocument(str(editable))
assert sorted(round(obj.Shape.Volume,4) for obj in opened.Objects)==expected
App.closeDocument(opened.Name)
imported = Part.Shape()
imported.read(str(step))
assert sorted(round(solid.Volume,4) for solid in imported.Solids)==expected
result = dict(checkpoint='CB-273',freecad=App.Version()[:3],components=len(expected),
              across_tank_gap_mm=original_gap,minimum_speaker_gap_mm=gaps,
              floor_depth_for_body_and_trial_reserve_mm=front+max(length,layout['transformer_depth_mm'])+depth['rear_reserve_mm'],
              body_depth_extents_mm=[front,front+length],plug_strip_mm=strip,
              modeled_intersections=0,native_and_step_reopened=True,physical_fit_verified=False)
(OUT/'floor-transformer-cad.json').write_text(json.dumps(result,indent=2)+'\n')
