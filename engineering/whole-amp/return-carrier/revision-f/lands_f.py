"""Build the separate F schematic. Keep the three new series breaks explicit."""
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy
import sys,json
HERE=Path(__file__).resolve().parent
D=HERE.parent
PARENT=D/'revision-e'
sys.path.insert(0,str(PARENT))
import lands_e as prior
from lands_e import read,base,draw_b
import package
LAND='R_1206_Panasonic_ERA8'
GUIDE='https://industrial.panasonic.com/cdbs/www-data/pdf/RDM0000/DMM0000COL17.pdf#page=1'
MODEL='https://industrial.panasonic.com/tw/products/pt/high-precision-chip-resistors/models/ERA8AEB4990V'
CONTROL=draw_b.control
BREAKS={'J7':('R1','1','BENCH_15V','R1_TOP'),'R18':('C10','2','LINP','AC_P'),'R19':('C11','2','LINN','AC_N')}


def target():
    rows=prior.target()
    original=read(PARENT/'evidence/intent.json')
    assert original==base.native_map(rows)
    for new,(ref,pin,old,name) in BREAKS.items():
        assert rows[ref]['pins'][pin]==old and new not in rows
        rows[ref]['pins'][pin]=name
        if new=='J7':
            part=deepcopy(rows['J1'])
            part.update(value='BIAS',pins={'1':old,'2':name})
        else:
            part=deepcopy(rows['R17'])
            part.update(value='499',pins={'1':name,'2':old},footprint=base.LIB+':'+LAND,datasheet=MODEL,
                fields={'Trial part':'ERA-8AEB4990V','China code':'C2075213',
                        'Carrier note':'499 ohms. 0.1%, 25 ppm/K. Check both signal polarities and loss of power.'})
        rows[new]=part
    view=base.native_map(rows)
    assert len(view)==65 and sum(len(r['pins'])for r in view.values())==153
    assert {k for k,v in original.items()if view[k]!=v}=={'R1','C10','C11'}
    for key,ends in {'R1_TOP':'J7.2 R1.1','AC_P':'C10.2 R18.1','AC_N':'C11.2 R19.1',
        'LINP':'R18.2 U2.10','LINN':'R19.2 U2.11','BIAS5':'R17.2 U1.5','MID_RAW':'R1.2 R2.1 C2.1 R17.1'}.items():
        assert {r+'.'+p for r,row in view.items()for p,n in row['pins'].items()if n==key}==set(ends.split())
    return rows


def footprint():
    # Panasonic's a, b and c refer to the inner gap, outer span and land width.
    gap,span,width=2.1,4.6,1.6
    assert 2<=gap<=2.4 and 4.4<=span<=5.0 and 1.2<=width<=1.8
    pos,length=(gap+span)/4,(span-gap)/2
    pads=[f'"{i}" smd rect (at {s*pos:.3f} 0)(size {length:.2f} {width})(layers "F.Cu" "F.Mask" "F.Paste")'
          for i,s in [(1,-1),(2,1)]]
    return package.make(LAND,'Panasonic ERA8, 3216. a 2.10, b 4.60, c 1.60 mm. '+GUIDE,
                        pads,(3.2,1.6),(2.55,1.15),[],'smd')


def cover(s):
    write=s.text
    def contacts(x,y,line,*args,**kw):
        if y==42:line='Keep the three dry contacts and the transformer off this board. J7 interrupts R1 only.'
        write(x,y,line,*args,**kw)
    with patch.object(s,'text',contacts):draw_b.COVER(s)
    write(16,146,'T05-F    J7    BIAS contact.    R18 and R19    Left input pair.    Sudden supply loss remains open.')


def equalizer(s):
    rail,write=s.rail,s.text
    def branch(name,pin,**kw):
        if pin=='R1.1':
            assert name=='BENCH_15V'
            rail('R1_TOP',pin,**kw)
            s.part('J7',81,96,flip=True,legend=(75,94,''))
            s.pin(name,'J7',1,'R',5)
            s.pin('R1_TOP','J7',2,'R',5)
        else:rail(name,pin,**kw)
    def notes(x,y,line,*args,**kw):
        if y==143:line='J7 is a separate normally open contact at R1. Keep the 2.2 µF input charge contact off the board.'
        if y==155:line='[HOLD] Check both supply transitions, stored charge, mute bias and sudden loss. Keep the board unpowered.'
        write(x,y,line,*args,**kw)
    with patch.object(s,'rail',branch),patch.object(s,'text',notes):prior.equalizer(s)


def control(s):
    connect,tag,put=s.net,s.label,s.part
    def position(ref,x,y,**kw):
        if ref in ('C10','C11'):kw['legend']=(54,y-4,'')
        put(ref,x,y,**kw)
    def series(name,*pts,**kw):
        if name in ('LINP','LINN'):
            n=10+int(name=='LINN')
            assert pts==('C'+str(n)+'.2','U2.'+str(n)) and not kw
            r='R'+str(n+8)
            wire=BREAKS[r][-1]
            y=39 if n==10 else 47
            s.part(r,74,y,horizontal=True,legend=(74,y-4,''))
            connect(wire,pts[0],r+'.1')
            tag(wire,(62,y))
            connect(name,r+'.2',pts[1])
        else:connect(name,*pts,**kw)
    def label(name,pt,*args,**kw):
        tag(name,(81,pt[1]) if name in ('LINP','LINN')else pt,*args,**kw)
    with patch.multiple(s,net=series,label=label,part=position):CONTROL(s)
    s.text(16,152,'[HOLD] R18 and R19 limit current. Verify the U2 input limits in every control state.')


def title(self,paper='A4'):
    return prior.title(self,paper).replace('(rev "T05-E")','(rev "T05-F")')


def draw(home):
    import seal_e
    seal_e.validate()
    assert D.parents[2] not in home.parents and home.name=='carrier-f'
    assert not list(home.glob('*.kicad_pcb'))
    rows=target()
    (home/'intent.json').write_text(json.dumps(base.native_map(rows),ensure_ascii=False,indent=1)+'\n')
    with patch.multiple(draw_b,cover=cover,title=title,contract=target,check=base.native_map,equalizer=equalizer,control=control):
        draw_b.run(home)
    pretty=home/(base.LIB+'.pretty')
    old=prior.LAND+'.kicad_mod'
    (pretty/old).write_bytes((PARENT/'board'/pretty.name/old).read_bytes())
    (pretty/(LAND+'.kicad_mod')).write_text(footprint())
    with (pretty/'CONTEXT.md').open('a')as f:
        f.write('\n## Precision parts\n\nCheck the [RESI pattern]('+prior.URL+') at R3 through R6, R15 and R17. Check the [Panasonic pattern]('+GUIDE+') at R18 and R19. Measure a 2.10 mm gap, 4.60 mm span and 1.60 mm land width on the latter pair.\n')
    print('lands_f.py',len(rows),'references')


if __name__=='__main__':
    assert __debug__
    draw(Path(sys.argv[1]).resolve())
