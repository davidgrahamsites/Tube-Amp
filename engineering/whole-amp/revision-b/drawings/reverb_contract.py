"""Reverb B electrical contract. Hold every new package or control path pending its own checks."""
from archive import devices
from pin_map import check
from contract import Contract
from reverb_parts import provision

PICK='PICKUP_REF'
DRIVE='DRIVE_REF'


def circuit(folder):
    contract=Contract(devices(check(folder,'Reverb')))
    edit,add=contract.replace,contract.add
    contract.drop('JR4 R609','Remove the external audio control. Use local gain control.')
    edit('R616',value='560',why='Limit the second mute current. Verify the new pulse and power rating.',package='')
    edit('U11',pins={5:'GND',6:'OTA_IO',7:'WET_BUF'},why='Use U11B as the wet current amplifier.')
    for ref,pin in [('JR3',2),('R606',2),('R607',2)]:
        edit(ref,pins={pin:PICK},why='Keep the pickup reference separate up to NT630.')
    for ref,pin in [('JR2',2),('R603',2),('C610',2),('C611',1),('C616',2),('C617',1)]:
        edit(ref,pins={pin:DRIVE},why='Return tank current to U10 and the supply capacitors before NT630.')
    add('NT630','Return junction','Device:NetTie_3','DRIVE_REF GND PICKUP_REF',
        'Join the pickup and drive paths once at the supply reference. Hold actual copper.')
    edit('D341',value='1N4007RLG',pins={2:'CATCH_TOP'},why='Put two resistors in series with the local diode.')
    for k,net in enumerate(['CATCH_TOP CATCH_MID','CATCH_MID COIL_REV']):
        add(f'R{680+k}','820','Device:R',net,'Damp local flyback current. Check pulse energy and voltage.',
            'Resistor_SMD:R_1210_3225Metric',fields={'MPN':'CRCW1210820RFKEA'})
    add('JR7','Wet command','Connector_Generic:Conn_01x04','VREF5 GND WET_PWM WET_ENABLE',
        'Four-wire command proposal. Check the reference current and shared path with JR6.')
    add('U630','LM13700','Amplifier_Operational:LM13700',
        'BIAS_ABC BIAS_D OTA_PLUS OTA_MINUS OTA_IO -15V GND BUF_LO BUF_HI GND +15V - PARK_M PARK_P - PARK_BIAS',
        'Use the first cell. Park the second. Check bias and inactive current with the actual part.',
        'Package_SO:SOIC-16_3.9x9.9mm_P1.27mm',fields={'MPN':'LM13700M/NOPB'},datasheet='https://www.ti.com/lit/ds/symlink/lm13700.pdf')
    add('U631','OPA134PA','Renegade_B:OPA134PA','- BIAS_E WET_TARGET -15V - BIAS_DRIVE +15V -',
        'Close the 5 V current servo. Keep pins 1, 5 and 8 open. Check bias loss during supply transitions.',
        'Package_DIP:DIP-8_W7.62mm',datasheet='https://www.ti.com/lit/ds/symlink/opa134.pdf')
    for i,nets in enumerate(['GND GND VREF5 LEVEL_SOURCE VREF5 WET_PWM','LEVEL_SLOW GND LEVEL_FAST WET_TARGET VREF5 WET_ENABLE']):
        add(f'U{632+i}','TS5A3159DBV','Analog_Switch:TS5A3159DBV',nets,
            'Select dry or wet. Force the dry endpoint independently during reset.',
            'Package_TO_SOT_SMD:SOT-23-6',fields={'MPN':'TS5A3159DBVR'},datasheet='https://www.ti.com/lit/ds/symlink/ts5a3159.pdf')
    for i,nets in enumerate(['DIODE_PAIR VREF5 DIODE_PAIR','DIODE_PAIR VREF5 BIAS_D','BIAS_BASE BIAS_E BIAS_ABC']):
        add(f'Q{630+i}','MMBT3906','Transistor_BJT:MMBT3906',nets,
            'Use the current mirror and PNP servo from the loaded wet model. Check emitter polarity.',
            'Package_TO_SOT_SMD:SOT-23',fields={'MPN':'MMBT3906LT1G'},datasheet='https://www.onsemi.com/pdf/datasheet/mmbt3906lt1-d.pdf')
    for i,(value,nets) in enumerate([
        ('100k','WET_TOP OTA_MINUS'),('1k','OTA_PLUS GND'),('1k','OTA_MINUS GND'),('150k','OFFSET_W OTA_MINUS'),
        ('200k','OTA_IO FEEDBACK_R'),('4.32k','DIODE_PAIR GND'),('1k','BIAS_DRIVE BIAS_BASE'),
        ('10k','VREF5 BIAS_E'),('100k','BIAS_DRIVE BIAS_E'),('1M','BIAS_ABC -15V'),
        ('100k','BUF_LO -15V'),('100k','BUF_HI -15V'),('1k','PARK_P GND'),('1k','PARK_M GND'),('1M','PARK_BIAS -15V'),
        ('47k','WET_PWM GND'),('47k','WET_ENABLE GND'),('47k','LEVEL_SOURCE LEVEL_SLOW'),('1.8k','VREF5 LEVEL_FAST')]):
        add(f'R{630+i}',value,'Device:R',nets,'Use local gain, offset, current and filter networks. Confirm tolerance.')
    for i,(value,nets) in enumerate([('100k','VREF5 OFFSET_W GND'),('50k','FEEDBACK_R WET_BUF WET_BUF')]):
        add(f'RV{630+i}',value,'Device:R_Potentiometer_Trim',nets,'Check offset first. Adjust full wet gain second.')
    for i,(value,nets) in enumerate([
        ('10p','OTA_IO WET_BUF'),('1n','BIAS_DRIVE BIAS_E'),('1u','WET_TARGET GND'),
        ('100n','+15V GND'),('100n','GND -15V'),('100n','+15V GND'),('100n','GND -15V'),
        ('100n','VREF5 GND'),('100n','VREF5 GND')]):
        add(f'C{630+i}',value,'Device:C',nets,'Confirm feedback, compensation, filter or local bypass on the fitted circuit.')
    key='Connector_JST:'
    edit('JR2',package=key+'JST_EH_B2B-EH-A_1x02_P2.50mm_Vertical',
         why='Use the selected keyed EH header. Check the actual EH housing and crimp.')
    edit('JR3',package=key+'JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical',
         why='Study a separate keyed PH pickup cable. Review the clearance beside C604.')
    edit('JR6',package='Renegade_B:Molex_6373_22232051',
         why='Match the 6373 pin row. Do not substitute a 6410 or a plain pin header.')
    edit('R601',package='Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal',
         why='Use the 1.37 megohm MBB part. Check the largest body and lead against the finished holes.')
    for ref in ('D603','D604','C603'):
        contract.changes.append((ref,'Carry the existing physical and fault holds forward.'))
    provision(contract.parts)
    return contract
