"""Build the trial page from the sealed G drawing. Keep unused purchasing fields blank."""
from uuid import NAMESPACE_URL, uuid5
import re

PAGE='01_filter.kicad_sch'
NETWORK={'R219':('499','EQMID','FB'),'R220':('499','FB','COMP'),'C148':('2.2n','COMP','GND')}


def uid(key):
    return str(uuid5(NAMESPACE_URL,'renegade:T05-G:U1B:trial:'+key))


def point(x,y):
    return f'{x*1.27:g} {y*1.27:g}'


def component(ref,x,y,angle,path):
    value=NETWORK[ref][0]
    dx,dy=(0,-6) if angle else (3,-1)
    align='' if angle else '(justify left)'
    def field(name,value,step,size):
        at=point(x+dx,y+dy+step)
        return (f'(property "{name}" "{value}" (at {at} {angle}) '
                f'(effects (font (size {size} {size})) {align}))')
    return (f'(symbol (lib_id "Device:{ref[0]}") (at {point(x,y)} {angle}) '
            f'(unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid {uid(ref)})'
            +field('Reference',ref,0,1.32)+field('Value',value,2,1.2)
            +f'(property "Footprint" "" (at {point(x,y)} {angle}) (effects (font (size 1 1)) (hide yes)))'
            +''.join(f'(pin "{n}" (uuid {uid(ref+str(n))}))' for n in (1,2))
            +f'(instances (project "T05_Return" (path "{path}" (reference "{ref}") (unit 1)))))')


def wire(a,b):
    assert (a[0]==b[0]) != (a[1]==b[1])
    return (f'(wire (pts (xy {point(*a)}) (xy {point(*b)})) '
            f'(stroke (width 0) (type default)) (uuid {uid(str((a,b)))}))')


def tag(label,x,y):
    global_net=label=='GND'
    kind='global_label' if global_net else 'label'
    shape='(shape passive) ' if global_net else ''
    direction='left' if global_net else 'left bottom'
    return (f'({kind} "{label}" {shape}(at {point(x,y)} 0) (effects (font (size 1.12 1.12)) '
            f'(justify {direction})) (uuid {uid(label)}))')


def build(text):
    paths=set(re.findall(r'\(project "T05_Return" \(path "([^"]+)"',text))
    assert len(paths)==1
    path=paths.pop()
    old=[line for line in text.splitlines() if line.startswith('(wire (pts (xy 77.47 156.21) (xy 105.41 156.21))')]
    assert len(old)==1
    entities=[component('R219',72,123,270,path),component('R220',61,128,0,path),
              component('C148',75,133,90,path),tag('FB',62,123),tag('COMP',63,133),
              tag('GND',83,133),f'(junction (at {point(61,123)}) (diameter 0) (color 0 0 0 0) (uuid {uid("tap")}))']
    routes=[[(61,123),(62,123),(69,123)],[(75,123),(83,123)],[(61,123),(61,125)],
            [(61,131),(61,133),(63,133),(72,133)],[(78,133),(83,133)]]
    for pts in routes:
        entities.extend(wire(a,b) for a,b in zip(pts,pts[1:]))
    replacements={old[0]:'\n'.join(entities),'(rev "T05-G")':'(rev "G trial")',
                  '02    Buffer the half-supply reference.':'02    U1B feedback trial. Keep the EQMID load on pin 7.',
                  '02     /     Input filter and bias':'02     /     Input filter and bias     /     U1B trial only'}
    # Clear two inherited labels from the wires beneath the text.
    for old_site,new_site,direction,target in (
            ('43.18 139.7 0','38.1 139.7 180','left','right'),
            ('111.76 99.06 180','111.76 99.06 0','right','left')):
        old_label,=[s for s in text.splitlines() if s.startswith('(global_label') and '(at '+old_site+')' in s]
        replacements[old_label]=old_label.replace(old_site,new_site).replace(direction,target)
    for old_part,new_part in replacements.items():
        assert text.count(old_part)==1
        text=text.replace(old_part,new_part)
    return text

