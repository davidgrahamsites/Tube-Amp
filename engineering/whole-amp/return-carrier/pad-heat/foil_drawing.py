"""Draw the local plane model and label the projected vias. Source is the supplement only."""
import json
import sys
import foil
import foil_topology as topology
import patterns

OUTPUT=foil.HERE/'evidence/planes.svg'


def draw():
    plan=json.loads(foil.first.PLAN.read_bytes())
    recipe=json.loads(foil.INPUT.read_bytes())
    selected=dict(patterns.layouts(plan))['selected']
    cut,report=topology.contour(plan,recipe,selected,recipe['nominal_smoothing_radius_mm'])
    shape='M'+'L'.join(f'{x:.4f},{y:.4f}'for x,y in cut.exterior.coords)+'Z'
    width,height=plan['ti']['extent']
    s=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 430" role="img">',
       '<title>Modeled copper under T05 pin 33. Two ground sheets and one power plane.</title>',
       '<rect width="760" height="430" fill="black"/>',
       '<g font-family="Arial,sans-serif" text-anchor="middle" font-size="24" fill="#e9f3ff">']
    for name,xpos,color in [('In1.Cu',130,'#136891'),('In2.Cu',380,'#92501b'),('B.Cu',630,'#136891')]:
        p=name=='In2.Cu'
        size=report['modeled_power_before_drilling_mm2'] if p else width*height
        role='Power'if p else 'Ground'
        s.append(f'<text x="{xpos}" y="34" font-weight="bold">{name}</text>')
        s.append(f'<g transform="translate({xpos} 216) scale(29)">')
        s.append(f'<rect x="{-width/2}" y="{-height/2}" width="{width}" height="{height}" fill="{color}"/>')
        if p:
            for sign in (-1,1):s.append(f'<path transform="scale(1 {sign})" d="{shape}" fill="#000"/>')
        for x,y in selected['holes']:
            for a in (x,-x):
                for b in (y,-y):
                    s.append(f'<circle cx="{a}" cy="{b}" r=".3" fill="#4ac5ee"/>')
                    s.append(f'<circle cx="{a}" cy="{b}" r=".1" fill="black"/>')
        s.append(f'<rect x="{-width/2}" y="{-height/2}" width="{width}" height="{height}" fill="none" stroke="#e3edf7" stroke-width=".035"/>')
        s.append(f'</g><text x="{xpos}" y="411">{role} · {size:.2f} mm²</text>')
    s.append('</g></svg>')
    return '\n'.join(s)+'\n'


if __name__=='__main__':
    image=draw()
    if '--save'in sys.argv:OUTPUT.write_text(image)
    assert OUTPUT.read_text()==image
    print('planes.svg matches the modeled clearance')
