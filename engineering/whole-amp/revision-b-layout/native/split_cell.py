"""Derive the two-body R22 candidate. Do not write either B1 source file."""
import re
from uuid import uuid5,NAMESPACE_URL

NEW='R145'
OLD_ID='8094ce6d-88fb-5945-b45c-97b2cce994ff'
SHEET='05_drive.kicad_sch'
PADS=(53.85,58.85)
PART='FMP200JR-52-200K'


def uid(key):
    return str(uuid5(NAMESPACE_URL,'renegade/b1/drive-thermal/'+key))


def clone(block):
    def swap(match):
        return match.group(1)+uid(match.group(2))
    return re.sub(r'(\(uuid "?)([a-f0-9-]{36})',swap,block)


def part_pair(original):
    assert original.count('"100k"')==1 and '"R22"' in original
    main=original.replace('"100k"','"200k"')
    second=clone(main).replace('"R22"','"'+NEW+'"')
    return main,second


def sheet(text):
    assert '"'+NEW+'"' not in text
    symbol,=[r for r in text.splitlines() if '"R22"' in r and OLD_ID in r]
    a,b=part_pair(symbol)
    b=b.replace('(at 237.49 ','(at 224.79 ').replace('(at 241.3 ','(at 228.6 ')
    assert '237.49 ' not in b and '241.3 ' not in b and uid(OLD_ID) in b
    top,=[r for r in text.splitlines() if r.startswith('(wire (pts (xy 212.09 127) (xy 237.49 127))')]
    upper,=[r for r in text.splitlines() if r.startswith('(wire (pts (xy 237.49 127) (xy 237.49 137.16))')]
    lower,=[r for r in text.splitlines() if r.startswith('(wire (pts (xy 237.49 144.78) (xy 237.49 154.94))')]
    dot,=[r for r in text.splitlines() if r.startswith('(junction (at 237.49 127)')]
    link='(wire (pts (xy 224.79 154.94) (xy 237.49 154.94)) (stroke (width 0) (type default)) (uuid '+uid('return')+'))'
    new=[top.replace('237.49','224.79'),clone(top).replace('212.09','224.79'),
          *[clone(row).replace('237.49','224.79') for row in (upper,lower,dot)],link]
    return text.replace(symbol,a+'\n'+b).replace(top,'\n'.join(new))


def board(text):
    assert f'"{NEW}"' not in text and text.count('(property "Reference" "R22"')==1
    j=text.index('(property "Reference" "R22"')
    start=text.rfind('\n\t(footprint ',0,j)+1
    end=text.index('\n\t(footprint ',j)
    original=text[start:end]
    assert original.count('(at 235.92 57 180)')==1 and OLD_ID in original
    a,b=part_pair(original)
    a=a.replace('(at 235.92 57 180)',f'(at 235.92 {PADS[0]} 180)')
    b=b.replace('(at 235.92 57 180)',f'(at 235.92 {PADS[1]} 180)').replace(OLD_ID,uid(OLD_ID))
    # Put each visible reference outside the pair.
    a=a.replace('(at 7.62 3.354 0)','(at -3.70 0 0)')
    b=b.replace('(at 7.62 3.354 0)','(at -3.70 0 0)')
    assert '(end 235.95 57)' in text
    z=text.replace(original,a+'\n'+b)
    track='\n\t(segment\n\t\t(start 235.95 57)\n\t\t(end 235.95 {})\n\t\t(width 0.3)\n\t\t(layer "In3.Cu")\n\t\t(net "DR_CF")\n\t\t(uuid "{}")\n\t)'
    i=z.index('\n\t(segment')
    z=z[:i]+''.join(track.format(y,uid('branch-'+str(y)))for y in PADS)+z[i:]
    assert z.count('(property "Reference" "'+NEW+'"')==1
    return z
