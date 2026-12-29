"""Local KiCad trial footprints with real drill diameters and model origins."""
from definition import *
LIB=CAD/'Renegade_P1.pretty'
def circ(layer,radius,weight=.15,x=0,y=0):
    return f'(fp_circle (center {x} {y})(end {x+radius} {y})(stroke(width {weight})(type solid))(fill no)(layer "{layer}"))'
def box(layer,a,b,c,d,w=.15):
    return f'(fp_rect (start {a} {b})(end {c} {d})(stroke(width {w})(type solid))(fill no)(layer "{layer}"))'
def pattern(name,p):
    xx,yy=p['xy']
    header=f'''(footprint "{name}" (version 20241229)(generator "pcbnew")(layer "F.Cu")
      (descr "Renegade P1 mechanical study. Review only.")
      (property "Reference" "REF**" (at 0 -15)(layer "F.SilkS")(effects(font(size 1 1)(thickness 0.16))))
      (property "Value" "{name}"(at 0 0)(layer "F.Fab")(hide yes)(effects(font(size 1 1)(thickness 0.16))))
      (attr through_hole)'''
    body=[]
    if name==POT:
        # Draw the round can and the tab apron. Circumscribe R12.5 in 5 degree steps.
        radius=12.5/math.cos(math.radians(2.5))
        outline=[tip([radius*math.cos(math.radians(a)),radius*math.sin(math.radians(a))]) for a in range(140,401,5)]
        outline.extend([(9.6,18.60),(2,20.25),(-2,20.25),(-9.6,18.60)])
        for a,b in zip(outline,outline[1:]+outline[:1]):
            body.append(f'(fp_line(start {a[0]} {a[1]})(end {b[0]} {b[1]})(stroke(width .05)(type solid))(layer "F.CrtYd"))')
        body+=[circ('F.Fab',12),circ('F.SilkS',12.25),circ('F.SilkS',1.75,x=-7.819,y=16.766)]
    if name==SOCKET:
        body+=[box('F.SilkS',-16.2,-4.88,16.2,4.88),box('F.CrtYd',-16.4,-5.05,16.4,5.05,.05),box('F.Fab',-16,-4.7,16,4.7),
               box('F.Fab',-WINDOW/2,-.9,WINDOW/2,.9),box('F.Fab',KEY_OFFSET-.43,-.9,KEY_OFFSET+.43,.9)]
    for j in p['pads']:
        x=round(j['xy'][0]-xx,5)
        y=round((j['xy'][1]-yy)*(-1 if p['back']else 1),5)
        style='thru_hole'if j['pin']else 'np_thru_hole'
        fmt='rect'if j['pin']=='A1'else 'circle'
        dia=j['diam']
        body.append(f'''(pad "{j['pin']}" {style} {fmt} (at {x} {y})(size {dia} {dia})(drill {j['drill']})(layers "*.Cu" "*.Mask"))''')
    if name!='Mount':
        body.append('(model "${KIPRJMOD}/../packages/'+name+'.step" (offset (xyz 0 0 0))(scale(xyz 1 1 1))(rotate(xyz 0 0 0)))')
    return header+'\n'+'\n'.join(body)+'\n)\n'
def write(parts):
    from j902 import footprint
    (LIB/(PH+'.kicad_mod')).write_text(footprint())
    for ref in ('RV1','J901'):
        p=parts[ref];key=p['package']
        (LIB/(key+'.kicad_mod')).write_text(pattern(key,p))
    table=CAD/'fp-lib-table'
    lines=table.read_text().strip()
    if 'Renegade_P1.pretty'not in lines:
        lines=lines[:-1]+'\n (lib (name "Renegade_P1") (type "KiCad") (uri "${KIPRJMOD}/Renegade_P1.pretty") (options "") (descr "Renegade P1 trial"))\n)'
        table.write_text(lines+'\n')
if __name__=='__main__':write(design())
