"""Derive keyed footprints for lead insulation. Preserve the production library originals."""
from sexpdata import loads,dumps,Symbol as S
from paths import TRIAL,footprint,CUSTOM
from interfaces import header

# Tuple x, y, width and height in the footprint's native mm coordinates.
# Nominal widths exceed the 1.0 mm groove floor. Check finished width, breakout and burrs.
GAPS={
 'J1001':(6,[1,3,4],12),'J1002':(6,[1,3,4],12),'J1003':(6,[1,3,4,5],12),
 'J1004':(6,[1,2,3,4,5],12),'J1007':(2,[1],12),
 'JP024':(6,[1,2,3,4,5],14),'JP025':(6,[1,2,3,4,5],14),
 'J1105':(2,[1],12),'J1106':(5,[1,2,3,4],12),'J1108':(2,[1],12),
 'J1110':(2,[1],14),'J1111':(3,[1,2],14)}
BODIES={
 'K3':('Relay_Wet',[(7.62,10.16,4.8,1.12)]),
 'C29':('MXH_Snap',[(5,0,1.3,11)]),'C30':('MXH_Snap',[(5,0,1.3,11)]),
 'J1109':('PC16_guard',[(5.08,7.5,1.3,27)])}


def geometry(ref):
    if ref in GAPS:
        n,seams,length=GAPS[ref]
        return f'G{n}_S{length}_'+''.join(map(str,seams)),[(round(7.62*(i-.5),4),0,1.3,length) for i in seams]
    if ref in BODIES:return BODIES[ref]
    return None,[]


def derive(source,name,holes,clear=False):
    src=loads(footprint(source).read_text())
    src[1]=name
    def keep(row):
        if not isinstance(row,list):return True
        if row[0]==S('fp_text') and row[2]=='K':return False
        if clear and str(row[0]).startswith('fp_') and any(isinstance(z,list) and z[:2]==[S('layer'),'F.SilkS'] for z in row):
            return False
        return True
    src=[q for q in src if keep(q)]
    for x,y,w,h in holes:
        src.append(loads(f'(pad "" np_thru_hole oval (at {x} {y}) (size {w} {h}) (drill oval {w} {h}) (layers "*.Cu" "*.Mask"))'))
    (TRIAL/(name+'.kicad_mod')).write_text(dumps(src)+'\n')
    return CUSTOM+':'+name


def assign(ref,base):
    name,holes=geometry(ref)
    if ref in GAPS:
        assert base==header('G'+str(GAPS[ref][0])),(ref,base)
    if holes:return derive(base,name,holes,True)
    if base.startswith('Diode_THT:'):
        return derive(base,'Bar_'+base.split(':')[1],[],False)
    return base
