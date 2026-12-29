"""Own the two case maps. Use local multi-unit symbols, with every pin visible."""
from pathlib import Path
from copy import deepcopy
import sys
from parts import ROOT,FILTER,BRIDGE,LIB
sys.path.insert(0,str(ROOT.parent/'revision-b/drawings'))
import drafting as eda

PINNAMES='MODSEL SDZ FAULTZ RINP RINN PLIMIT GVDD GAIN/SLV GND LINP LINN MUTE AM2 AM1 AM0 SYNC AVCC PVCC PVCC BSNL OUTNL GND OUTPL BSPL GND BSNR OUTNR GND OUTPR BSPR PVCC PVCC PowerPAD'.split()
ROLE={3:'open_collector',7:'power_out',16:'bidirectional',
      **{n:'power_in'for n in (9,17,18,19,22,25,28,31,32,33)},
      **{n:'output'for n in (21,23,27,29)},**{n:'passive'for n in (20,24,26,30)}}
# Coordinates count down from each unit center. The adapter reverses local Y.
UNITS=[
    (12,39,[(10,-30),(11,-22),(2,-6),(12,18),(3,34)],
     [(4,-31),(5,-27),(1,-18),(6,-8),(7,-3),(8,7),(13,15),(14,19),(15,23),(16,31)],[]),
    (14,35,[(30,-26),(29,-12),(26,9),(27,23)],[(24,-29),(23,-15),(20,7),(21,21)],[]),
    (12,31,[(18,-20),(19,-14),(22,-3),(17,11),(9,23)],
     [(31,-20),(32,-14),(28,-3),(25,11),(33,23)],[])]
def scaffold(name,url,land):
    a=eda.parse(f'(symbol "{name}" (pin_names (offset 1.25)) (exclude_from_sim no) (in_bom yes) (on_board yes))')
    for i,(field,value)in enumerate([('Reference','U'),('Value',name),('Footprint',land),('Datasheet',url),('ki_locked','')]):
        a.append(eda.parse(eda.prop(field,value,0,(-7+2*i if i<2 else 0),hide=i>1)))
    return a


def bridge():
    name='TPA3128D2'
    a=scaffold(name,BRIDGE,LIB+':DAP0032_PowerPAD')
    seen=[]
    for i,(w,h,left,right,_) in enumerate(UNITS,1):
        body=f'(rectangle (start {eda.xy((-w,h))})(end {eda.xy((w,-h))})(stroke (width 0.254)(type default))(fill (type background)))'
        unit=['symbol',f'{name}_{i}_1',eda.parse(body)]
        for pins,x,rot in ((left,-w-4,0),(right,w+4,180)):
            for n,y in pins:
                seen.append(n)
                p=(f'(pin {ROLE.get(n,"input")} line (at {eda.xy((x,-y))} {rot})(length 5.08)'
                   f' (name "{PINNAMES[n-1]}" {eda.effects(1.30)})(number "{n}" {eda.effects(1.15)}))')
                unit.append(eda.parse(p))
        a.append(unit)
    assert sorted(seen)==list(range(1,34))
    return a


def op_amp():
    # The library triangle has the same physical 8-pin allocation. Keep only its pin and drawing primitives.
    name='TLV9152'
    a=scaffold(name,FILTER,'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm')
    a[2]=eda.parse('(pin_names (offset 0.127))')
    for unit in deepcopy(eda.children(eda.library('Amplifier_Operational:TL072'),'symbol')):
        unit[1]=unit[1].replace('TL072',name)
        a.append(unit)
    assert set(n for u in range(1,4)for n,_ in eda.pin_positions(a,u,0,0,0))==set(map(str,range(1,9)))
    return a


def write(folder):
    symbols=[op_amp(),bridge()]
    text='(kicad_symbol_lib (version 20241209) (generator "kicad_symbol_editor")\n'
    text+='\n'.join(eda.serialize(q)for q in symbols)+'\n)\n'
    (folder/(LIB+'.kicad_sym')).write_text(text)
    (folder/'sym-lib-table').write_text('(sym_lib_table (version 7)\n'
        f' (lib (name "{LIB}")(type "KiCad")(uri "${{KIPRJMOD}}/{LIB}.kicad_sym")(options "")(descr "T05 pin maps")))\n')
    result={}
    for x in symbols:
        x[1]=LIB+':'+x[1]
        result[x[1]]=x
    return result
