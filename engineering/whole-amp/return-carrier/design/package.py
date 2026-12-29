"""TI 4210213-2/E and 5 mm pitch film drawing adapter. Dimensions in mm."""
from pathlib import Path
from uuid import uuid5,NAMESPACE_DNS
from parts import LIB,BRIDGE

TI='DAP0032_PowerPAD'
FILM='C_Film_P5_Wide'


def make(name,desc,pads,body,edge,mark,kind):
    w,h=body
    x,y=edge
    def tag(t):return f'(uuid {uuid5(NAMESPACE_DNS,"renegade/t05/"+name+"/"+str(t))})'
    def box(a,b,layer,width):
        return (f'(fp_rect (start {-a} {-b})(end {a} {b}) (stroke (width {width})(type default))'
                f'(fill none) (layer "{layer}") {tag(layer)})')
    lines=[f'(footprint "{name}" (version 20241229) (generator "pcbnew")(layer "F.Cu")',
       f'(descr "{desc}") (attr {kind})',
       f'(property "Reference" "REF**" (at 0 {-y-1} 0)(layer "F.SilkS") {tag("ref")}'
       ' (effects (font (size 0.8 0.8)(thickness 0.13))))',
       f'(property "Value" "{name}" (at 0 {y+1} 0)(layer "F.Fab") {tag("value")}'
       ' (effects (font (size 0.8 0.8)(thickness 0.12))))',
       box(x,y,'F.CrtYd',.05),box(w*.5,h*.5,'F.Fab',.1)]
    for j,(a,b,c,d) in enumerate(mark):
        lines.append(f'(fp_line (start {a} {b})(end {c} {d})(stroke (width 0.15)(type default))(layer "F.SilkS"){tag("mark"+str(j))})')
    for j,p in enumerate(pads):
        lines.append('(pad '+p+' '+tag(j)+')')
    return '\n'.join(lines+[')',''])


def thermal_grid():
    # Coordinates relative to the device center. These are board vias, not solderable leads.
    return [(x,y,.6,.20)for x in (-1.95,-.65,.65,1.95)for y in (-5.05,-4.25,-3.45,-2.65,2.65,3.45,4.25,5.05)]


def dap():
    # Number down the left side and up the right side. The lead mask expansion is per edge.
    lands=[]
    for n in range(1,33):
        x=-3.7 if n<=16 else 3.7
        y=round(.65*((n-1 if n<=16 else 32-n)-7.5),3)
        lands.append(f'"{n}" smd rect (at {x} {y})(size 1.8 0.3)(layers "F.Cu" "F.Mask" "F.Paste")(solder_mask_margin 0.07)')
    # The center is solder-mask defined. The stencil assumption is 0.127 mm.
    lands.extend(['"33" smd rect (at 0 0)(size 5.20 11.00)(layers "F.Cu")(zone_connect 2)',
                  '"" smd rect (at 0 0)(size 4.11 4.36)(layers "F.Mask" "F.Paste")'])
    silk=[(-3.15,-5.68,3.15,-5.68),(-3.15,5.68,3.15,5.68),(-4.5,-5.5,-3.6,-5.5),(-4.5,-5.5,-4.5,-5.32)]
    return make(TI,'TPA3128D2 DAP 32+1. TI 4210213-2/E with separate thermal vias. Confirm via tenting and stencil before issue. '+BRIDGE+'#page=38',
                lands,(6.1,11),(4.9,5.9),silk,'smd')


def film():
    pads=[f'"{n}" thru_hole {shape} (at {x} 0)(size 2.0 2.0)(drill 1.0)(layers "*.Cu" "*.Mask")(remove_unused_layers no)'
          for n,shape,x in [(1,'rect',-2.5),(2,'circle',2.5)]]
    return make(FILM,'Unpolarized film. Form the leads at 5 mm pitch. Trial body allowance 8.4 x 7.6 mm.',
        pads,(8.4,7.6),(4.65,4.25),[(-4.35,-3.95,4.35,-3.95),(-4.35,3.95,4.35,3.95),
             (-4.35,-3.95,-4.35,3.95),(4.35,-3.95,4.35,3.95)],'through_hole')


def write(folder):
    folder=Path(folder)
    lib=folder/(LIB+'.pretty')
    lib.mkdir(exist_ok=True)
    for name,text in [(TI,dap()),(FILM,film())]:
        (lib/(name+'.kicad_mod')).write_text(text)
    (lib/'CONTEXT.md').write_text("""# T05 local footprints

The carrier designer owns these lands.

## Inputs
Check the TI 4210213-2/E drawing and the film capacitor drawings.

## Process
Run package.py through the top-level design generator. Check the center mask and stencil separately. Verify every hole size and pad number.

## Outputs
Keep one DAP and one film footprint. Both remain engineering trials.

## Human check
Confirm the pin 1 mark. Compare the 32 plated holes and the central opening with the assembly process. Check actual lead width and pitch.
""")
    (folder/'fp-lib-table').write_text('(fp_lib_table (version 7)\n'
        f' (lib (name "{LIB}") (type "KiCad") (uri "${{KIPRJMOD}}/{LIB}.pretty") (options "") (descr "T05 trial lands")))\n')
