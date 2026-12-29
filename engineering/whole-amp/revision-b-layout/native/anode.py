"""Check two equal plate loads together with the two-body cathode load. Keep B1 unchanged."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import split_cell as cathode
import split_check as check
from split_cell import SHEET,PART,uid,clone

NEW='R146'
OLD_ID='a5022bd7-e0da-5dc6-8c45-79b7b129220f'
PADS=(94.5,100.5)


def clone_pair(original):
    assert original.count('"100k"')==1 and '"R21"' in original
    main=original.replace('"100k"','"200k"')
    return main,clone(main).replace('"R21"','"'+NEW+'"')


def sheet(text):
    text=cathode.sheet(text)
    assert '"'+NEW+'"' not in text
    symbol,=[r for r in text.splitlines() if '"R21"' in r and OLD_ID in r]
    a,b=clone_pair(symbol)
    b=b.replace('(at 189.23 ','(at 201.93 ').replace('(at 193.04 ','(at 205.74 ')
    assert '189.23 ' not in b and '193.04 ' not in b and uid(OLD_ID) in b
    def row(start):
        q,=[r for r in text.splitlines() if r.startswith(start)]
        return q
    top=row('(wire (pts (xy 189.23 41.91) (xy 189.23 50.8))')
    below=row('(wire (pts (xy 189.23 58.42) (xy 189.23 69.85))')
    lower=row('(wire (pts (xy 189.23 69.85) (xy 209.55 69.85))')
    dot=row('(junction (at 209.55 69.85)')
    seg=[top.replace('50.8','46.99'),clone(top).replace('41.91','46.99'),
         clone(dot).replace('209.55 69.85','189.23 46.99'),
         clone(lower).replace('209.55','201.93').replace('69.85','46.99'),
         '(wire (pts (xy 201.93 46.99) (xy 201.93 50.8)) (stroke (width 0) (type default)) (uuid '+uid('anode-feed')+'))',
         clone(below).replace('189.23','201.93')]
    down=[lower.replace('209.55','201.93'),'(wire (pts (xy 201.93 69.85) (xy 209.55 69.85)) (stroke (width 0) (type default)) (uuid '+uid('anode-tap')+'))',
          '(junction (at 201.93 69.85) (diameter 0) (color 0 0 0 0) (uuid '+uid('anode-low')+'))']
    return text.replace(symbol,a+'\n'+b).replace(top,'\n'.join(seg)).replace(lower,'\n'.join(down))


def board(text):
    text=cathode.board(text)
    assert f'"{NEW}"' not in text and text.count('(property "Reference" "R21"')==1
    j=text.index('(property "Reference" "R21"')
    start=text.rfind('\n\t(footprint ',0,j)+1
    end=text.index('\n\t(footprint ',j)
    original=text[start:end]
    assert original.count('(at 234.24 94.5 180)')==1 and OLD_ID in original
    a,b=clone_pair(original)
    b=b.replace('(at 234.24 94.5 180)',f'(at 234.24 {PADS[1]} 180)').replace(OLD_ID,uid(OLD_ID))
    a=a.replace('(at 7.62 3.354 0)','(at -3.70 0 0)')
    b=b.replace('(at 7.62 3.354 0)','(at -3.70 0 0)')
    z=text.replace(original,a+'\n'+b)
    def track(x,w,layer,net):
        return (f'\n\t(segment\n\t\t(start {x} 94.5)\n\t\t(end {x} {PADS[1]})\n\t\t(width {w})\n'
                f'\t\t(layer "{layer}")\n\t\t(net "{net}")\n\t\t(uuid "{uid("anode-"+net)}")\n\t)')
    i=z.index('\n\t(segment')
    z=z[:i]+track(234.3,.5,'In2.Cu','B_PRE')+track(219,.3,'In3.Cu','DR_P3')+z[i:]
    assert z.count('(property "Reference" "'+NEW+'"')==1
    return z


def run(folder):
    with TemporaryDirectory(dir=folder) as tmp,patch.object(check,'design',sys.modules[__name__]):
        here=Path(tmp)
        verdict=check.check(here)
        verdict['inputs']['split_cell.py']=check.sha(Path(cathode.__file__))
        verdict['cathode_y_mm']=list(cathode.PADS)
        dest=folder/'main-both.kicad_pcb'
        (here/check.MAIN.name).replace(dest)
        (here/SHEET).replace(dest.with_suffix('.kicad_sch'))
        check.dump(dest.with_suffix('.json'),verdict)
        print('anode.py',verdict['pcb'],verdict['native'],flush=True)


if __name__=='__main__':run(Path(sys.argv[1]).resolve())
