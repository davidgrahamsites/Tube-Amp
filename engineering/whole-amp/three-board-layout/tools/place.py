"""Generate fresh CB-123 placement files. Run with KiCad Python and an empty output folder."""
import argparse
import json
import re
from packing import place_group
from relay_channels import populate
from legends import position as place_legends
import os
import shutil
from pathlib import Path
import pcbnew as k

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'pcb-measured-r/boards'
REVERB = ROOT / 'harness-integration/results/reverb-connector-candidate'
SIZES = {'Main': (158, 107), 'PowerControl': (248, 93), 'Reverb': (100, 72)}
# Millimetres in board coordinates. Each reserve removes space from the packing search.
RESERVES = {'Main': [(124, 9, 26, 19, 'PA return / mute')],
            'PowerControl': [(195, 8, 43, 25, 'MAIN / BYPASS driver cells'), (187, 77, 19, 12, 'U4 T7'), (124, 77, 16, 12, 'U6 T7')],
            'Reverb': []}
FEEDS = {
    'R801': ('5.6', 'CTRL_RAW', 'U4_FEED_MID'),
    'R802': ('1.6', 'U4_FEED_MID', 'U4_FILTERED_IN'),
    'R803': ('10', '+12V', 'U5_FEED_MID'),
    'R804': ('9.1', 'U5_FEED_MID', 'U5_FILTERED_IN'),
}
MM = 1_000_000


def connect(board, registry, pad, name):
    if name not in registry:
        registry[name] = k.NETINFO_ITEM(board, name)
        board.Add(registry[name])
    pad.SetNet(registry[name])


def add_feeds(board, registry):
    libroot=Path(os.environ.get('KICAD10_FOOTPRINT_DIR','/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints'))
    library='Resistor_THT'
    package='R_Axial_DIN0918_L18.0mm_D9.0mm_P25.40mm_Horizontal'
    result=[]
    for ref,(value,first,last) in FEEDS.items():
        part=k.FootprintLoad(str(libroot/(library+'.pretty')),package)
        part.SetFPID(k.LIB_ID(library,package))
        part.SetReference(ref)
        part.SetValue(value+'R AC05')
        part.SetPosition(vec(120,80))
        for pad in part.Pads():
            connect(board,registry,pad,{'1':first,'2':last}[pad.GetNumber()])
        board.Add(part)
        result.append(part)
    return result


def vec(x, y):
    return k.VECTOR2I(round(x * MM), round(y * MM))


def body(f):
    b = f.GetBoundingBox(False, False)
    return tuple(i / MM for i in (b.GetX(), b.GetY(), b.GetWidth(), b.GetHeight()))


def move_box(f, x, y):
    bx, by, _, _ = body(f)
    f.SetPosition(f.GetPosition() + vec(x - bx, y - by))


def frame(board, x, y, w, h, layer):
    s = k.PCB_SHAPE(board)
    s.SetShape(k.SHAPE_T_RECT)
    s.SetStart(vec(x, y))
    s.SetEnd(vec(x + w, y + h))
    s.SetLayer(layer)
    s.SetWidth(k.FromMM(0.05 if layer == k.Edge_Cuts else 0.2))
    board.Add(s)


def generate(name, output):
    w, h = SIZES[name]
    labels = ['Power', 'Control'] if name == 'PowerControl' else [name]
    board = k.BOARD()
    groups, occupied, fixed, named_nets, targets = {}, [], [], {}, {}
    source_boards = []
    for label in labels:
        folder = REVERB if label == 'Reverb' else BASE
        src = k.LoadBoard(str(folder / ('Renegade_'+label+'.kicad_pcb')))
        source_boards.append(src)
        groups[label] = []
        for original in src.GetFootprints():
            ref = original.GetReference()
            if label == 'Control' and ref in ('H1','H2','H3','H4','U4','U6'):
                continue
            copy = k.FOOTPRINT(original)
            for pad in copy.Pads():
                net = pad.GetNetname()
                if label == 'Control' and ref in ('C205','U5') and net=='+12V':
                    net='U5_FILTERED_IN'
                if label == 'Control' and ref=='C202' and net=='CTRL_RAW':
                    net='U4_FILTERED_IN'
                if net:
                    connect(board,named_nets,pad,net)
            board.Add(copy)
            if ref in ('H1','H2','H3','H4'):
                pos = {'H1':(5,5),'H2':(w-5,5),'H3':(w-5,h-5),'H4':(5,h-5)}[ref]
                copy.SetPosition(vec(*pos))
            elif label=='Power' and ref in ('C12','C13','C25','C26'):
                copy.SetOrientationDegrees(90)
                col=('C12','C13','C25','C26').index(ref)
                move_box(copy,3+38.2*col,11 if col==0 else 1.5)
            elif label == 'Control' and ref in ('U5','U7'):
                # Rear-edge connection proposals for the remote stud-mounted heat sinks.
                copy.SetOrientationDegrees(180)
                move_box(copy, {'U5':142,'U7':107}[ref], h-8)
            elif ref == 'JR4':
                # Rotate the original service geometry to exit at the short board edge.
                copy.SetOrientationDegrees(original.GetOrientationDegrees()+90)
                pad = next(p for p in copy.Pads() if p.GetNumber()=='1')
                copy.SetPosition(copy.GetPosition() + vec(w-9.5,36)-pad.GetPosition())
            else:
                groups[label].append(copy)
                continue
            x,y,bw,bh = body(copy)
            occupied.append((x-1,y-1,bw+2,bh+2))
            fixed.append(copy)
    if name=='PowerControl':
        template=next(f for f in fixed if f.GetReference()=='H1')
        for ref,x,y in [('H5',112,6),('H6',92,85)]:
            # New NPTH supports sit between the film envelopes; tray drilling stays provisional.
            hole=k.FootprintLoad(str(Path(os.environ.get('KICAD10_FOOTPRINT_DIR','/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints'))/'MountingHole.pretty'),'MountingHole_3.2mm_M3')
            hole.SetFPID(template.GetFPID())
            hole.SetReference(ref)
            hole.SetValue(template.GetValue())
            hole.SetPosition(vec(x,y))
            board.Add(hole)
            fixed.append(hole)
            a,b,c,d=body(hole)
            occupied.append((a-1,b-1,c+2,d+2))
        groups['Control'].extend(add_feeds(board,named_nets))
        fixed.extend(populate(board,named_nets,connect,move_box))
    if name=='Main':
        pkg='TDK_B32776M4476J000'
        for i in range(4):
            film=k.FootprintLoad(str(ROOT/'three-board-layout/packages/Renegade_Trial.pretty'),pkg)
            film.SetFPID(k.LIB_ID('Renegade_Trial',pkg))
            film.SetReference('C'+str(801+i))
            film.SetValue('47u 450V '+pkg[4:])
            film.SetPosition(vec(80+46*(i%2),58+32*(i//2)))
            for pad in film.Pads():
                connect(board,named_nets,pad,'PA340_RAIL' if pad.GetNumber()=='1' else 'PA_LOCAL_RETURN')
            board.Add(film)
            occupied.append(body(film))
            fixed.append(film)
    frame(board,0,0,w,h,k.Edge_Cuts)
    for x,y,bw,bh,title in RESERVES[name]:
        occupied.append((x,y,bw,bh))
        frame(board,x,y,bw,bh,k.Dwgs_User)
        t = k.PCB_TEXT(board)
        t.SetText(title)
        t.SetLayer(k.Dwgs_User)
        t.SetTextSize(vec(1.25,1.25))
        t.SetPosition(vec(x+bw/2,y+bh/2))
        board.Add(t)
    for label,parts in groups.items():
        zones={'Power':(1,1,165,h-2),'Control':(150,1,w-151,h-2)}
        zone=zones.get(label,(1,1,w-2,h-2))
        dims={'Power':(160,175),'Control':(230,110),'Reverb':(160,100),'Main':(290,140)}
        sw,sh=dims[label]
        hv=set(re.findall(r"A.NetName == '([^']+)'", (BASE/('Renegade_'+label+'.kicad_dru')).read_text())) if label in ('Main','Power') else set()
        if label=='Control':
            hv=set(re.findall(r"A.NetName == '([^']+)'", (BASE/'Renegade_Power.kicad_dru').read_text()))
        if label=='Main': hv.add('PA340_RAIL')
        for f in parts:
            pos=f.GetPosition()
            targets[f.GetReference()]=(zone[0]+pos.x/MM/sw*zone[2],zone[1]+pos.y/MM/sh*zone[3])
        walls=[]
        if label=='Main':
            chassis=json.loads((ROOT/'three-board-layout/chassis.json').read_text())
            ox,oy=chassis['horizontal_board_origins']['Main']
            width,depth,_=chassis['outer_xyz']
            wall=chassis['wall']
            pocket=chassis['rear_pocket_width']
            walls=[(-ox,-oy,width,wall),(-ox,depth-wall-oy,width,wall),
                   ((width-pocket)/2-wall-ox,depth-wall-chassis['rear_step']-oy,pocket+2*wall,chassis['rear_step']+wall)]
        place_group(parts,zone,occupied,fixed,hv,move_box,targets,walls)
    place_legends(board,w,h)
    prefix = 'Renegade_'+name
    k.SaveBoard(str(output/(prefix+'.kicad_pcb')),board)
    original_name = 'Renegade_'+labels[0]
    folder = REVERB if name == 'Reverb' else BASE
    for ext in ('.kicad_pro','.kicad_dru'):
        dest=output/(prefix+ext)
        shutil.copyfile(folder/(original_name+ext),dest)
        if name=='Main' and ext=='.kicad_dru':
            with dest.open('a') as rules:
                rules.write("""(rule "PA rail functional spacing" (condition "A.NetName == 'PA340_RAIL' || B.NetName == 'PA340_RAIL'") (constraint clearance (min 5.5mm)))\n""")
        if ext=='.kicad_pro':
            settings=json.loads(dest.read_text())
            settings['meta']['filename']=prefix+ext
            if 'schematic' in settings:
                settings['schematic']['top_level_sheets']=[]
            dest.write_text(json.dumps(settings,indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    out = parser.parse_args().destination
    out.mkdir(exist_ok=True, parents=True)
    if any(out.glob('*.kicad_pcb')):
        parser.error('Use a fresh directory to preserve manual layout edits.')
    for board_name in SIZES:
        generate(board_name,out)
    table=(BASE/'fp-lib-table').read_text().strip()[:-1]
    (out/'fp-lib-table').write_text(table+' (lib (name "Renegade_Trial") (type "KiCad") (uri "${KIPRJMOD}/../packages/Renegade_Trial.pretty") (options "") (descr "CB-123 trial package")))\n')
