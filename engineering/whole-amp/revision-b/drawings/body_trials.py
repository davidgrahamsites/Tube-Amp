"""Build or check unplaced component trials. Never open, alter or create a board."""
from main_parts import FILMS,AXIAL,LIB,label
import sys


def outline(key,pitch,length,width,drill,axial=False):
    x=pitch/2
    a=round(x-length/2,4)
    b=round(x+length/2,4)
    y=width/2
    pad=round(drill+1.0,3)
    side=max(b,pitch+pad/2)
    top=max(y,pad/2)
    left=min(a,-pad/2)
    lines=[f'(footprint "{key}" (version 20241229) (generator "renegade_drawings")','  (layer "F.Cu")',
           '  (descr "Development only. Maximum body. Check leads, insulation and temperature. No production release.")',
           '  (tags "Renegade trial only")']
    def prop(k,v,pos,layer):
        lines.append(f'  (property "{k}" "{v}" (at {x:g} {pos:g} 0) (layer "{layer}") (effects (font (size 1 1) (thickness 0.15))))')
    prop('Reference','R' if axial else 'C',-top-1.8,'F.SilkS')
    prop('Value',key,top+1.8,'F.Fab')
    lines.append('  (attr through_hole)')
    def body(x1,y1,x2,y2,layer,thick=.1,kind='rect'):
        fill=' (fill none)' if kind=='rect' else ''
        lines.append(f'  (fp_{kind} (start {x1:g} {y1:g}) (end {x2:g} {y2:g}) (stroke (width {thick:g}) (type default)){fill} (layer "{layer}"))')
    body(a,-y,b,y,'F.Fab')
    if axial:
        body(0,0,a,0,'F.Fab',.1,'line')
        body(b,0,pitch,0,'F.Fab',.1,'line')
        body(a-.15,-y-.15,b+.15,y+.15,'F.SilkS',.12)
    else:
        for z in (-top-.2,top+.2):body(a,z,b,z,'F.SilkS',.12,'line')
    body(left-.6,-top-.6,side+.6,top+.6,'F.CrtYd',.05)
    for i,pos in enumerate([0,pitch]):
        shape='circle' if i else 'rect'
        lines.append(f'  (pad "{i+1}" thru_hole {shape} (at {pos:g} 0) (size {pad:g} {pad:g}) (drill {drill:g}) (layers "*.Cu" "*.Mask"))')
    return '\n'.join(lines+[')',''])


def build(write=False):
    files={}
    for row in FILMS+AXIAL:
        refs,mpn,value,pitch,length,width,height,wire,error,drill=row
        key=label(mpn)
        path=LIB/(key+'.kicad_mod')
        payload=outline(key,pitch,length,width,drill,row in AXIAL)
        assert files.setdefault(path,payload)==payload
        if write and not path.exists():path.write_text(payload)
        assert path.read_text()==payload,path
    print('Checked',len(files),'unplaced component outlines')


if __name__=='__main__':build('--create' in sys.argv)
