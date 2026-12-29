"""Verify the proposed capacitor envelope against both fixed board records and the tray."""
import argparse
from pathlib import Path
import json
import re
import shapely as sh
from main_paths import ROOT, adapter, survey, center_check, options

HERE = Path(__file__).resolve().parent
OUT = HERE/'evidence/checks.json'
inputs = {}


def stamp(file):
    inputs[str(file.relative_to(ROOT))] = adapter.sha(file)
    return inputs[str(file.relative_to(ROOT))]


def read(name):
    file = ROOT/name
    stamp(file)
    return adapter.read(file)


def frozen(tag, trial):
    g = read(f'evidence/{tag}-geometry.json')
    board = adapter.pcb(tag)
    assert g['pcb_hash'] == stamp(board)
    assert g['audit_hash'] == stamp(ROOT/f'evidence/{tag}-audit.json')
    raw = board.read_text()
    assert float(re.search(r'\(thickness ([\d.]+)\)',raw)[1]) == trial['thickness']
    faces = re.findall(r'\(footprint [^\n]+\n\s*\(layer "([^"]+)"',raw)
    assert len(faces) == len(g['parts']) and set(faces)=={'F.Cu'}
    return g


def stack(t, tray, source, fit):
    part = source['mxh']
    vent = source['vent']
    body = part['nominal_length_mm'] + part['length_tol_mm']
    diam = part['nominal_OD_mm'] + part['OD_tol_mm']
    assert vent['diameter_mm'][0] <= diam <= vent['diameter_mm'][1]
    main, power, thickness = t['main'][2], t['power'][2], t['thickness']
    ceiling = tray['outer_xyz'][2] - t['top_reserve']
    lead = part['SN_projection_mm'] + part['projection_tol_mm']
    underside = main - thickness
    tail = underside - t['tail_below_board']
    room = tail - power
    assert abs(room - fit['z']['bare_space_above_power_to_main_tails_mm']) < 1e-6
    gap = room - body
    return dict(diameter=diam,body=body,top_z=power+body,underside_z=underside,
        tail_z=tail,ceiling_z=ceiling,headroom_to_board=underside-power-body,
        headroom_to_tails=gap,vent_margin=gap-vent['min_clear_mm'],
        tray_margin=gap-t['required_vertical_trial'],
        ceiling_to_top=ceiling-power-body,main_to_ceiling=ceiling-main,
        power_under_to_floor=power-thickness-tray['wall'],
        lead_below_power=lead-thickness,lead_to_floor=power-lead-tray['wall'],
        tail_budget_to_floor=power-thickness-t['tail_below_board']-tray['wall'],
        sink_total_height_spare=ceiling-tray['wall']-tray['sink_height'])


def to_tray(t, board, x, y):
    return (x+t[board][0], y+t[board][1])


def distances(t, tray, fit, center, radius, power, main, plug):
    point = sh.Point(center)
    tray_point = sh.Point(to_tray(t, 'power', *center))

    def gap(shape):
        return tray_point.distance(shape)-radius

    def part_box(tag, p):
        x,y,u,v = p['box']
        return sh.box(*to_tray(t,tag,x,y),*to_tray(t,tag,u,v))

    outline=sh.Polygon([to_tray(t,'main',*p) for p in main['outline']])
    assert outline.contains(tray_point)
    hardware={tag+'.'+k:gap(part_box(tag,v)) for tag, parts in (
            ('main',main['parts']),('power',power['parts']))
            for k,v in parts.items() if k.startswith('H')}
    assert len(hardware)==10
    sinks={k:gap(sh.box(*v)) for k,v in fit['sink_boxes'].items()}
    tabs={k:gap(part_box('power',power['parts'][k])) for k in fit['tabs']}
    sweep=plug['trial']
    plugs={k:gap(part_box('power',v)) for k,v in sweep['G'].items()}
    rev=t['reverb'][0]+tray['reverb']['mated_height']
    g=gap(part_box('power',sweep['left_full']))
    return dict(tray_xy=list(tray_point.coords[0]),main_overlap_inset=gap(outline.boundary),
         rear_recess=gap(sh.box(*fit['pocket'])),sinks=sinks,regulator_boxes=tabs,
         support_boxes=hardware,reverb_face=tray_point.x-radius-t['reverb'][0],
         reverb_header_trial=tray_point.x-radius-rev,plug_boxes=plugs,J1109_sweep=g,
         min_main_header=min((gap(part_box('main',v)),k) for k,v in main['parts'].items() if k.startswith('J')))


def housing(tray, cab):
    w,d,h=tray['outer_xyz']
    driver = cab['speaker_adapter_option']
    baffle=cab['baffle']
    rx=driver['frame_diameter_mm']/2
    depth=max(driver['depth_current_mm'],driver['depth_earlier_mm'])+driver['adapter_thickness_mm']
    room=cab['cabinet']['user_measurements']
    cover=room['upper_cover_installed_AB']['distance_mm']
    return dict(frame_radius=rx, tray_top_over_axis_no_overlap=rx+h,
         coplanar_top_overlap=rx+h-baffle['speaker_center_y_from_top_inferred_mm'],
         depth_to_magnet_example=depth,
         projected_depth_excess=d+depth-cover, bare_upper_depth_balance=cover-d,
         centered_side_budget=(min(room['A_front_clear_width_mm'],room['A_rear_clear_width_mm'])-w)/2)


def rounded(row):
    if isinstance(row,float):
        return round(row,6)
    if isinstance(row,dict):
        return {k:rounded(v) for k,v in row.items()}
    if isinstance(row,(list,tuple)):
        return [rounded(v) for v in row]
    return row


def run():
    t=read('fit/trial.json')
    tray=read('../three-board-layout/chassis.json')
    cab=read('../mechanical/fit-register.json')
    fit=read('evidence/fit.json')
    assert t==fit['settings'] and t['main'][:2]==t['power'][:2]
    assert all(inputs[path]==fit['inputs'][Path(path).name] for path in list(inputs)[:3])
    src=read('can-parts/sources.json')
    assert src['mpn']=='600MXH56MEFCSN22X35'
    main, base, reverb=[frozen(k,t) for k in ('main','power','reverb')]
    assert max(a for a,b in reverb['outline'])==100
    assert t['reverb'][2]+max(b for a,b in reverb['outline'])==fit['z']['reverb_z_max_mm']
    for ext in ('.kicad_pro','.kicad_dru'):
        stamp(adapter.pcb('main',ext))
    for name in ('current/adapter.py','fit/vent/check.py','fit/vent/main_paths.py'):
        stamp(ROOT/name)
    power=read('clearance/evidence/power-geometry.json')
    assert power['pcb_hash']==read('clearance/evidence/checks.json')['audit']['board_hash']
    assert power['outline']==base['outline']
    plug=read('mating/evidence/sweep.json')
    pg=read('mating/evidence/power-geometry.json')
    assert pg['pcb_hash']==plug['verified_board']
    for ref in ['C29','C30',*fit['tabs']]:
        assert power['parts'][ref] == base['parts'][ref]
    for ref in [*plug['trial']['G'], 'J1109']:
        assert power['parts'][ref]['origin']==pg['parts'][ref]['origin']
    stages=stack(t,tray,src,fit)
    obstacles=survey(main)
    radius=stages['diameter']/2
    rows={}
    for ref in ('C29','C30'):
        terminals=[p[2:4] for p in power['parts'][ref]['pads'] if p[0]]
        assert len(terminals)==2
        center=tuple(sum(pair)/2 for pair in zip(*terminals))
        screen=center_check(obstacles,main['layers'],center,radius)
        assert len(screen['axis_boxes']) and len(screen['fills'])==2
        plan=distances(t,tray,fit,center,radius,power,main,plug)
        assert min(plan['support_boxes'].values())>0 and plan['main_overlap_inset']>0
        holes={str(e):options(obstacles,center,radius,e) for e in (0.25,0.50)}
        assert all(not r.get('meets_axis') for case in holes.values() for r in case)
        rows[ref]=dict(board_xy=center,plan=plan,main=screen,hole_trials=holes)
    return rounded(dict(units='mm, areas in mm²',inputs=inputs,loopviz=adapter.version(),
         trial_power=power['pcb_hash'],main=main['pcb_hash'],stack=stages,parts=rows,
         cabinet_examples=housing(tray,cab),centered_holes_on_B1=False,hardware_verified=False,release=False))


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--write',action='store_true')
    update=args.parse_args().write
    result=run()
    if update:
        OUT.write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    assert result==json.loads(OUT.read_text())
    print('B1 vent check matched. Both cans clear the height screen. Both axes are obstructed on Main.')
