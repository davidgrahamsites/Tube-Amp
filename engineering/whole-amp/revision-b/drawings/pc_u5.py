"""Protect the local 5 V regulator. Maintain distinct RTN and GND nodes."""
from pc_base import R,C,CP,SMALL,BYPASS,S23,DPAIR

RETURN='BRK_RTN'
RHFP='Package_DFN_QFN:Texas_RHF0024A_VQFN-24-1EP_4x5mm_P0.5mm_EP2.65x3.65mm'
SIX='Package_TO_SOT_SMD:SOT-23-6'


def breaker(c):
    why='Latch on excess branch current. Check the real start and trip windows.'
    pins={i:'' for i in range(1,26)}
    pins.update({8:'+12V',9:'+12V',10:'BRK_UV',12:'BRK_OV',14:'BRK_SHDN',15:RETURN,
                 17:'GND',19:'BRK_LIMIT',20:'BRK_SLEW',23:'BRK_OUT',24:'BRK_OUT',25:RETURN})
    c.add('U210','TPS26601RHFR','Renegade_B:TPS26601RHFR',pins,why,RHFP)
    for n,(value,a,b) in enumerate([('76.8k','+12V','BRK_UV'),('10k','BRK_UV',RETURN),
            ('105k','+12V','BRK_OV'),('10k','BRK_OV',RETURN),('26.7k','BRK_LIMIT',RETURN)],220):
        c.add('R'+str(n),value,R,f'{a} {b}',why,SMALL)
    c.add('C220','1u',C,'BRK_SLEW BRK_RTN',why)
    c.add('C221','1u',C,'BRK_OUT GND',why)


def logic(c):
    c.replace('R803',value='8.2',pins={1:'BRK_OUT'},package='',why='Screen the 10 W pair and use a separate support.')
    c.replace('R804',value='8.2',package='',why='Screen the 10 W pair and use a separate support.')
    c.replace('U5',pins={3:'U5_OUT'},why='Keep the unfiltered pin local.')
    c.replace('C206',pins={1:'U5_OUT'},why='Bypass the unfiltered pin.')
    for r,nets in [('D210','U5_LOCAL U5_OUT'),('D211','U5_FILTERED_IN U5_LOCAL')]:
        c.add(r,'B340LA','Device:D_Schottky',nets,'Keep one reverse block after a shorted junction.',
            'Renegade_Trial:Diodes_B340LA_SMA')
    c.add('R225','0.33',R,'U5_OUT U5_DAMP','Damp the series inductor.','Resistor_SMD:R_2512_6332Metric')
    c.add('L201','470n','Device:L','U5_DAMP +5V','Isolate the logic decoupling from U5.')
    c.add('C222','47u',CP,'+5V GND','Local bulk storage on the filtered side.')


def detector(c):
    why='Detect a failed U5 pass element even with low input current.'
    c.add('U211','TLV1805DBVR','Renegade_B:TLV1805DBVR','FIVE_TRIP GND FIVE_REF FIVE_SAMPLE GND +12V',why,SIX)
    c.add('U212','LM4040A25IDBZR','Renegade_B:LM4040A25IDBZR','FIVE_REF GND -',why,S23)
    c.add('C223','100n',C,'+12V GND',why,BYPASS)
    c.add('R226','27.4k',R,'+12V FIVE_REF',why,SMALL)
    c.add('R227','11.7k',R,'+5V FIVE_SAMPLE',why,SMALL)
    c.add('R228','10k',R,'FIVE_SAMPLE GND',why,SMALL)
    c.add('D212','BAV199',DPAIR,'FIVE_TRIP FIVE_FB -',why,S23)
    c.add('R229','8.2k',R,'FIVE_FB FIVE_SAMPLE','Keep the fault latched. Check unintended return current.',SMALL)
    for n,out,ret in [(1,'DUMP_GATE','GND'),(2,'STOP_GATE',RETURN)]:
        a=228+2*n
        c.add(f'R{a}','100',R,f'FIVE_TRIP {out}',why,SMALL)
        c.add(f'R{a+1}','100k',R,f'{out} {ret}',why,SMALL)
    c.add('Q201','FQP30N06L','Transistor_FET:Q_NMOS_GDS','DUMP_GATE DUMP_D GND',why,'Package_TO_SOT_THT:TO-220-3_Vertical')
    c.add('R234','2.7',R,'U5_FILTERED_IN DUMP_D','Pull the input down while the breaker opens. Verify pulse duty.')
    c.add('Q202','2N7002P','Transistor_FET:Q_NMOS_GSD','STOP_GATE BRK_RTN BRK_SHDN',why,S23)
