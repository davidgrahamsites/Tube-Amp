"""Draw actual B1 and B1-T copper at two trace entries. Dimensions in board millimeters."""
from xml.sax.saxutils import escape
import sys
from shapely import Point, box, get_parts, union_all
from copper import HERE, E, load, load_board, metal

def panel(board, xy, net, width, layer, x0, y0, before=None):
    x,y = xy
    unit = 384/width
    cut = box(x-width/2, y-width*.245, x+width/2,y+width*.245)
    shapes = [(n,g.intersection(cut)) for n,g in metal(board,layer) if g.intersects(cut)]
    focus = union_all([g for n,g in shapes if n==net])
    holes = union_all([Point(v.x,v.y).buffer(v.drill/2,quad_segs=64)
                       for v in [*board.pads(),*board.vias] if v.drill and v.geom.intersects(cut)])
    assert holes.contains(Point(x,y))
    group = [f'<g transform="translate({x0} {y0})">']
    def draw(shapes, color):
        for geom in get_parts(shapes.intersection(cut)):
            if geom.geom_type != 'Polygon' or geom.is_empty:
                continue
            curves = []
            for loop in (geom.exterior,*geom.interiors):
                curves.append('M'+' '.join(f'{192+(a-x)*unit:.2f},{96+(b-y)*unit:.2f}' for a,b in loop.coords)+'Z')
            group.append(f'<path fill="{color}" fill-rule="evenodd" d="{"".join(curves)}"/>')
    draw(union_all([g for n,g in shapes if n!=net]),'#374658')
    draw(focus,'#ee995a')
    if before is not None:
        added = focus.difference(before).difference(holes)
        assert added.area>.01
        draw(added,'#5be2f3')
    draw(holes,'black')
    group += ['</g>']
    return ''.join(group),focus

def render():
    art = ['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="600" viewBox="0 0 900 600" font-family="Helvetica,Arial,sans-serif" font-size="18" fill="white">',
           '<title>Plated trace entries before and after selective teardrops</title>',
           '<rect width="900" height="600" fill="black"/>',
           '<g text-anchor="middle" font-size="22" font-weight="bold"><text x="225" y="36">B1 · Original</text><text x="675" y="36">B1-T · Added copper in cyan</text></g>']
    for i,(key,xy,net,w,label) in enumerate([
            ('power',(292.875,22),'DB_CH',3.3,'Power and Control · DB_CH via'),
            ('reverb',(40.2,28.41),'SEND_IN',6.5,'Reverb · D602 pin 1')]):
        f,new,_ = load(key)
        old = load_board(HERE.parent/'mated-review'/key/f.name)
        y=90+i*258
        baseline,shape=panel(old,xy,net,w,'F.Cu',33,y)
        changed,_=panel(new,xy,net,w,'F.Cu',483,y,shape)
        art += [f'<text text-anchor="middle" x="450" y="{y-12}" fill="#c2d4e8">{escape(label)} · F.Cu · {w:.2f} mm view</text>',baseline,changed]
        for x in (33,483):
            art.append(f'<rect x="{x}" y="{y}" width="384" height="192" stroke="#3d5266" fill="none"/>')
    return '\n'.join(art+['</svg>',''])

if __name__ == '__main__':
    assert __debug__
    svg = E/'entries.svg'
    text=render()
    if sys.argv[1:] == ['--save']:
        svg.write_text(text)
    assert svg.read_text()==text
