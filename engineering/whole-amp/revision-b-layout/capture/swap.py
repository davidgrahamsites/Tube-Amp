"""Substitute one leaded junction per active diode. Check polarity by function and net."""
import re
from paths import R

BIAS={'D440','D441','D442'}
CATCH={'D510','D511'}
POWER={**{ref:'Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal' for ref in BIAS},
       **{ref:'Renegade_B1:UF4007_P15' for ref in CATCH}}


def expected(board,ref,part):
    value=part['value']
    pins=part['pins']
    if board=='power':
        if ref in BIAS:
            assert value=='BAV199' and pins['2']==pins['3']
            return 'BAV21',{'1':pins['2'],'2':pins['1']}
        if ref in CATCH:
            assert value=='US1M' and pins=={'1':'B_RAW','2':'B_SCREEN'}
            return 'UF4007',pins
    return value,pins


def diode():
    for src in sorted((R/'cad/power').glob('*.kicad_sch')):
        for line in src.read_text().splitlines():
            if line.startswith('(symbol "Device:D" '):
                assert '(at -3.81 0 0)' in line and '(name "K"' in line
                return line
    raise ValueError('KiCad single junction missing')


def convert(source):
    """Remove only the three local shorts for the unused junctions. Retain active endpoints."""
    if '"Reference" "D510"' in source:
        assert source.count('"Value" "US1M"')==2
        return source.replace('"US1M-13-F"','"UF4007-E3/54"').replace('"US1M"','"UF4007"').replace('Both US1M','Both UF4007')
    if '"Reference" "D440"' not in source:return source
    assert '(symbol "Device:D" ' not in source
    removed=set()
    extend={}
    points=set()
    for x,y in [(12065,6096),(12065,10414),(17399,10414)]:
        def point(a,b):
            return f'{a/100:g} {b/100:g}'
        q=point(x,y+508)
        r=point(x,y+1016)
        s=point(x+1270,y+1016)
        t=point(x+1270,y)
        points.add(t)
        removed.update([(q,r),(r,s),(t,s)])
        extend[point(x-762,y)]=point(x-381,y)
        extend[point(x+762,y)]=point(x+381,y)
    result=[]
    hits=0
    for row in source.splitlines():
        if row.startswith('(symbol "Device:D_Dual_Series_AKC"'):
            row=diode()
        elif row.startswith('(symbol (lib_id "Device:D_Dual_Series_AKC")'):
            assert re.search(r'\(property "Reference" "(D44[012])"',row)
            row=re.sub(r'(lib_id )"Device:D_Dual_Series_AKC"(\) \(at \S+ \S+) 0\)',r'\1"Device:D"\2 180)',row)
            row=row.replace('"BAV199"','"BAV21"').replace('"BAV199,215"','"BAV21"')
            row=re.sub(r'\(pin "3" \(uuid [^)]+\)\)','',row)
            # Move identifiers with the anode and cathode when renumbering.
            row=re.sub(r'\(pin "([12])" ',lambda m:'(pin "'+str(3-int(m[1]))+'" ',row)
            hits+=1
        elif row.startswith('(wire '):
            a,b=re.match(r'\(wire \(pts \(xy ([^)]+)\) \(xy ([^)]+)\)',row).groups()
            if (a,b) in removed:
                removed.remove((a,b))
                continue
            for z in (a,b):
                if z in extend:row=row.replace('(xy '+z+')','(xy '+extend.pop(z)+')')
        elif row.startswith('(junction '):
            pt=re.search(r'\(at ([^)]+)\)',row)[1]
            if pt in points:
                points.remove(pt)
                continue
        elif row.startswith('(text '):
            row=row.replace('One active junction in each separate BAV199 package','One BAV21 trial junction per package')
            row=row.replace('Pin 1 is the anode. Tie pin 3 to pin 2 on D440, D441 and D442.',
                            'D440, D441 and D442. Pin 1 is the cathode. Check leakage and transfer voltage.')
        result.append(row)
    assert hits==3 and not any([extend,removed,points])
    return '\n'.join(result)+'\n'
