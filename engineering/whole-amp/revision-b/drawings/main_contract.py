"""Main B. Carry forward the held pin map. Retire the old return amplifier explicitly."""
from pin_map import check,data
from contract import Contract

HTRIM='Potentiometer_THT:Potentiometer_Bourns_3296W_Vertical'
SMALL='Resistor_SMD:R_0603_1608Metric'
R='Device:R'
C='Device:C'


def original(folder):
    # Start from the full electrical record. Keep the external jacks, even though they have no holes.
    checked=check(folder,'Main')
    src=data(folder,'Main')['parts']
    retired={r for r in src if r in ('NT901','JM904','JM905','L920','L921') or
             r.startswith(('C92','C80','R92','R93','R94')) or r in ('R950','R951','U902','U903','U904','U905')}
    assert len(retired)==53 and set(checked['no_board_location'])-retired=={'J3','J4'},(
          len(retired),set(checked['no_board_location'])^retired)
    assert retired-set(checked['no_board_location'])=={'C801','C802','C803','C804'}
    parts={}
    for ref,row in src.items():
        dev=row['symbol']
        if ref not in retired:
            if ref.startswith('JM'):dev=f"Connector_Generic:Conn_01x{len(row['pins']):02}"
            elif ref.startswith('K'):dev='Relay:G5V-2'
            elif ref.startswith('H'):dev='Mechanical:MountingHole'
            elif ref.startswith('R'):dev=R
            elif ref.startswith('C'):dev='Device:C_Polarized' if ref in ('C1','C5') else C
            elif ref=='U900':dev='Amplifier_Operational:OPA2134'
        pins={k:('' if n.startswith('unconnected-') else n) for k,n in row['pins'].items()}
        parts[ref]=dict(device=dev,pins=pins,value=row['value'],footprint=row['footprint'])
    assert {(r,k) for r,p in parts.items() if r not in retired for k,n in p['pins'].items() if not n}=={
           ('J4','SN'),('JM036','3'),('U901','1'),('U901','5'),('U901','8')}
    contract=Contract(parts)
    contract.drop(' '.join(sorted(retired)),'Remove the PA340 return and optical switches. Check the external return separately.')
    return contract


def grade(c,tag,start,end,value,i):
    """One blocking pair. The first capacitor on the gain path uses the existing C8 reference."""
    mid=tag+'_HALF'
    why='Limit the effect of one film short. Grade the midpoint independently.'
    for j,(a,b) in enumerate([(start,mid),(mid,end)]):
        if tag=='GAIN' and j==0:c.replace('C8',value=value,package='',pins={2:b},why=why)
        else:c.add('C'+str(i+j),value,C,f'{a} {b}',why)
    nodes=[start,tag+'_HIGH',mid,tag+'_LOW','GND']
    for j in range(4):c.add('R'+str(i+j),'11M',R,' '.join(nodes[j:j+2]),why)
    if tag!='GAIN':c.add('R'+str(i+4),'10M',R,end+' GND','Set the tone input DC return.')


def circuit(folder):
    c=original(folder)
    for r in ('J3','J4'):
        c.parts[r]['external']=True
        c.replace(r,value='SEND' if r=='J3' else 'RETURN',why='Mount on the panel. Leave the jack off the board.')
    for r in ('K1','K2'):c.replace(r,value='G5V-2-H1 DC12',why='Keep the de-energized throws visible.')
    for r in ('D331','D332'):c.replace(r,value='1N4007RLG',why='Check the parallel catch at D333 as well.')
    for r in ('R24','R43'):
        c.replace(r,package='',why='Check the VR37 body and hole fit before assigning a package.')
    for r in ('C2','C9','C15'):
        c.replace(r,package='',why='Check the new film body and pitch before use.')
    grade(c,'CL','CL_P1','TONE_FEED','220n',120)
    grade(c,'GAIN','DR_P1','DR_GAIN_TOP','47n',130)
    grade(c,'DR','DR_CF','DR_FEED','470n',140)
    for r,net in [('R5','TONE_FEED'),('C2','TONE_FEED'),('R23','DR_FEED'),('C15','DR_FEED')]:
        c.replace(r,pins={1:net},why='Put both tone feeds behind the block.')
    c.replace('U901',device='Renegade_B:OPA134PA',pins={2:'FX_FB',3:'FX_IN'},
         why='Use the TI single amplifier pin table. Leave pins 1, 5 and 8 open.')
    c.replace('R908',pins={2:'FX_IN'},why='Name the positive input.')
    c.replace('R909',value='5.76k',pins={1:'FX_TRIM',2:'FX_FB'},package=SMALL,
        why='Set the low gain stop with a separate trim. Check the 20 dB bridge.')
    c.replace('R910',pins={1:'FX_FB',2:'FX_TAP'},package=SMALL,why='Use the selected 0603 feedback pair.')
    c.replace('R911',pins={1:'FX_TAP'},package=SMALL,why='Use the selected 0603 feedback pair.')
    c.add('RV901','5k','Device:R_Potentiometer_Trim','FX_TRIM GND GND',
        'Tie wiper to end. An open wiper gives maximum resistance.',HTRIM)
    c.add('JM906','Filter input','Connector_Generic:Conn_01x02','FX_LV_GAIN_OUT GND',
        'Fixture boundary to the one-stage filter. No PA340 branch.')
    c.add('JM907','Dry return','Connector_Generic:Conn_01x02','PA_RETURN_TO_MIX GND',
        'Return the muted transformer signal to JM901. Keep both primary outputs floating.')
    c.replace('C22',value='270p',package='',why='Limit the phase inverter differential signal at high frequency.')
    c.add('C150','22p',C,'OT_4 NFB_NODE','Check the lead across R31 with actual winding and stray capacitance.')
    c.replace('C21',pins={2:'PRES_STOP'},why='Limit minimum resistance at full presence.')
    c.add('R150','12k',R,'PRES_STOP PRES_TOP','Allow for presence tolerance and maximum setting.')
    c.add('R151','4.7',R,'OT_4 DAMP','Check power at high frequency before selecting this resistor.')
    c.add('C151','2.2u',C,'DAMP GND','AC couple the damping load at the fixed 4 ohm tap.')
    assert not any(n.startswith('Net-') for p in c.parts.values() for n in p['pins'].values())
    from main_parts import select
    select(c)
    return c
