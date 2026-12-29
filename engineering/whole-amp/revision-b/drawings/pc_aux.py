"""Split the rectifier, protected U4 branch and audio regulators. Keep the early bank separate."""
from pc_base import C,CP,R,SMALL,boundary

T7='Renegade_B:LT3086IT7'
CASE='Capacitor_THT:CP_Radial_D5.0mm_P2.00mm'
CHIP='Capacitor_SMD:C_1210_3225Metric'


def supply(c):
    why='Match the external seven-lead regulator circuit. Check tab isolation and local bypass.'
    c.drop('D205 D207','Remove both paths to the raw supply. A short at D205 could bypass both cutoffs. Check LT3086 reverse stress independently.')
    for d in range(201,205):
        c.replace(f'D{d}',value='STPST10H100SB',why='Show both anodes. The tab is the cathode.')
    c.replace('JC021',value='1755765',why='Show the Phoenix Contact header number.')
    c.replace('JC022',value='B2P-VH-B',why='Show the keyed return.')
    boundary(c,'JC032','Cutoff input','CTRL_RAW GND')
    boundary(c,'JC033','Cutoff output','U4_SAFE GND')
    boundary(c,'JC034','Detector A','U4_ENABLE +12V GND')
    c.replace('R801',value='3',pins={1:'U4_SAFE'},package='',why='Screen two separate 3 W feed resistors. Retain both cutoffs.')
    c.replace('R802',value='3',package='',why='Check pulse clearance at one shorted resistor.')
    c.add('U4','LT3086IT7',T7,'U4_ILIM U4_SET +12V GND U4_FILTERED_IN U4_ENABLE -',why,external=True)
    c.add('U6','LT3086IT7',T7,'GND U6_SET +15V GND CTRL_RAW CTRL_RAW -',why,external=True)
    for i,r,a,b in [(240,'232k','+12V','U4_SET'),(241,'10k','+12V','GND'),(242,'11k','U4_SAFE','U4_ENABLE'),
                     (243,'1.8k','U4_ILIM','GND'),(244,'976','U4_ILIM','U4_COMP'),(245,'287k','+15V','U6_JOIN'),(247,'4.99k','U6_SET','U6_JOIN'),
                     (246,'13.3k','+15V','GND')]:
        c.add(f'R{i}',r,R,f'{a} {b}',why,SMALL)
    c.add('C240','12n',C,'U4_COMP GND',why,'Capacitor_SMD:C_0805_2012Metric')
    for n,net in [(241,'U4_FILTERED_IN'),(242,'CTRL_RAW')]:
        c.add(f'C{n}','22u 50V',CP,net+' GND','Add input storage for a remote raw feed.',CASE)
    for n,net in [(243,'+12V'),(244,'+15V'),(245,'+12V'),(246,'+15V'),(247,'+12V'),(248,'+15V')]:
        c.add(f'C{n}','10u',C,net+' GND','Check at least 10 uF ceramic per rail at operating bias and temperature.',CHIP)
    c.replace('U7',value='LM7915CT/NOPB',device='Regulator_Linear:LM7915_TO220',
        why='Use the 17.5 V input limit for the TI device. The ST part requires 18.5 V for its output range.')
    c.parts['U7']['datasheet']='https://www.ti.com/lit/ds/symlink/lm79.pdf'
    c.replace('C214',package=CASE,why='Use the 2 mm pitch of the 5 mm diameter 50YXJ22M5X11.')
    # U7 still needs reverse discharge protection when input magnitude collapses.
    c.replace('D208',pins={2:'NEG_RETURN'},why='Leave one barrier if a discharge diode shorts. Recheck differential voltage.')
    c.add('D213','1N4007','Device:D','NEG_RETURN NEG_RAW',
        'Check reverse current and fault stress at U7.','Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal')
