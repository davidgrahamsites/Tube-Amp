"""CB-122 low-voltage regulator cells, from dual_relay_load.regulator_control."""
from pathlib import Path
import os
import pcbnew as k

LIBRARY = Path(os.environ.get('KICAD10_FOOTPRINT_DIR','/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints'))
AXIAL = ('Resistor_THT', 'R_Axial_DIN0614_L14.3mm_D5.7mm_P20.32mm_Horizontal')
SOT89 = ('Package_TO_SOT_SMD', 'SOT-89-3')
CHIP = ('Resistor_SMD', 'R_1206_3216Metric')
CERAMIC = ('Capacitor_SMD', 'C_0805_2012Metric')


def channels():
    for row, name in enumerate(('MAIN','BYPASS')):
        vin, adj, out, cath = [name+'_'+label for label in ('DRIVER_IN','LED_A','REG_OUT','LED_K')]
        y=9.0+12*row
        yield ('R'+str(805+row), '330R CPF3330R00FKE14', AXIAL, 196,y,
               ('CUTOFF_SWITCHED_BUS',vin))
        yield ('U'+str(801+row),'LM317LIPK',SOT89,221,y,(adj,out,vin))
        yield ('C'+str(805+row),'100n',CERAMIC,228,y,(vin,'GND'))
        yield ('R'+str(807+row),'10k',CHIP,232,y,(vin,'GND'))
        yield ('R'+str(809+row),'110R',CHIP,228,y+5,(out,adj))
        yield ('R'+str(811+row),'6.8k',CHIP,233,y+5,(adj,cath))


def populate(board, net_table, connect, move_box):
    result=[]
    for ref,value,(lib,package),x,y,nets in channels():
        f=k.FootprintLoad(str(LIBRARY/(lib+'.pretty')),package)
        f.SetFPID(k.LIB_ID(lib,package))
        f.SetReference(ref)
        f.SetValue(value)
        for pad in f.Pads():
            connect(board,net_table,pad,nets[int(pad.GetNumber())-1])
        board.Add(f)
        move_box(f,x,y)
        result.append(f)
    return result
