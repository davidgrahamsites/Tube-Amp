"""RPW0010A component side. TI 4225183/A sheets 2 and 3. All dimensions in mm."""
from intent_g import F,LIB,ACTIVE,HERE
from package import make

def lands():
    # One horizontal and one vertical rounded rectangle share each corner terminal.
    items=[]
    def rounded(n,x,y,w,h,layers='F.Cu" "F.Mask'):
        rr=.05/min(w,h)
        mask='(solder_mask_margin 0.04)'if 'F.Mask'in layers else ''
        items.append(f'"{n}" smd roundrect (at {x:.5f} {y:.5f})(size {w} {h})(roundrect_rratio {rr:.8f})(layers "{layers}")'+mask)
    for sx,sy,n in [(-1,-1,1),(-1,1,4),(1,1,7),(1,-1,10)]:
        rounded(n,sx*.9,sy*.7,.6,.30)
        rounded(n,sx*.725,sy*.875,.25,.65)
        rounded('',sx*.9,sy*.6875,.6,.275,'F.Paste')
        rounded('',sx*.7125,sy*.875,.225,.65,'F.Paste')
    for sx,sy,n in [(-1,-1,2),(-1,1,3),(1,1,8),(1,-1,9)]:
        rounded(n,sx*.9,sy*.225,.60,.25,'F.Cu" "F.Mask" "F.Paste')
    for sx,n in [(-1,5),(1,6)]:
        rounded(n,sx*.25,0,.30,2.4)
        for sy in (-1,1):rounded('',sx*.25,sy*.63,.28,1.06,'F.Paste')
    assert len(items)==26
    return make('RPW0010A','TI LM73100. RPW0010A, 4225183/A. 0.100 mm stencil trial. '+ACTIVE['U5'],
        items,(2,2),(1.5,1.5),[(-1.37,-1.37,-.9,-1.37),(-1.37,-1.37,-1.37,-.90)],'smd')


def install(folder):
    lib=folder/(LIB+'.pretty')
    src=F/'board'/lib.name
    lib.mkdir(exist_ok=True)
    for f in src.glob('*.kicad_mod'):
        match=HERE/'packages/G_Control.pretty'/f.name
        if match.is_file():assert match.read_bytes()==f.read_bytes()
        (lib/f.name).write_bytes(f.read_bytes())
    (lib/'RPW0010A.kicad_mod').write_text(lands())
    assert len(list(lib.glob('*.kicad_mod')))==5
    (folder/'fp-lib-table').write_bytes((src.parent/'fp-lib-table').read_bytes())
    (lib/'CONTEXT.md').write_text("""# Local T05-G lands

## Inputs
Use the four F footprints, the control part audit and [TI 4225183/A](https://www.ti.com/lit/ds/symlink/lm7310.pdf#page=50).

## Process
Run lands_g.py through the drawing builder. Inspect each plotted aperture. Positive Y runs down in the component view. Check the shared pin numbers on the L-shaped lands.

## Outputs
Use these study lands with T05-G only. Mask, plated holes and solder paste remain process trials.

## Human check
Locate pin 1 at upper left. Check the two separate windows on each long center land. Verify the plating, stencil thickness and actual part fit before any release.
""")


if __name__=='__main__':
    import sys
    from pathlib import Path
    home=Path(sys.argv[1]).resolve()
    assert home.name=='carrier-g'and HERE.parents[3] not in home.parents
    install(home)
