"""Electrical checkpoint E. Native pins on the T05 bench carrier only. No amplifier high winding."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
NAME='T05_Return'
LIB='T05_Study'
BRIDGE='https://www.ti.com/lit/ds/symlink/tpa3128d2.pdf'
FILTER='https://www.ti.com/lit/ds/symlink/tlv9152.pdf'
X='https://www.we-online.com/components/products/datasheet/744325650.pdf'
TOP='BENCH_15V'
RSM='Resistor_SMD:R_0603_1608Metric'
CAP={'0603':'0603_1608','0805':'0805_2012','1206':'1206_3216','1812':'1812_4532'}
WIRE='Connector_Wire:SolderWire-0.5sqmm_1x02_P4.6mm_D0.9mm_OD2.1mm'
AUDIO='Connector_Wire:SolderWire-0.25sqmm_1x02_P4.5mm_D0.65mm_OD2mm'
PROBE='TestPoint:TestPoint_Pad_D1.5mm'
G='GND'
CROSS={G,TOP,'EQ_OUT'}
TAGS=('Hold for model and fit checks','No order or power release')


def parts():
    rows={}
    def add(ref,value,device,pins,land,maker='',code='',url='',note='',board=True):
        if isinstance(pins,str):pins=pins.split()
        assert ref not in rows
        rows[ref]=dict(value=value,device=device,pins={str(i):(''if x=='-'else x)for i,x in enumerate(pins,1)},
            footprint=land,datasheet=url,
            fields={'Trial part':maker,'China code':code,'Carrier note':note},
            pad_only=not board)
    def cap(i,value,pair,pkg='0805',maker='',code='',note=''):
        add('C'+str(i),value,'Device:C',pair,'Capacitor_SMD:C_'+CAP[pkg]+'Metric',maker,code,note=note)
    def r(i,value,pair,maker='',code=''):
        add('R'+str(i),value,'Device:R',pair,RSM,maker,code)
    def tp(i,label,node):
        add('TP'+str(i),label,'Connector:TestPoint',[node],PROBE,board=False)
    def terminals(i,value,pair,land):
        add('J'+str(i),value,'Connector_Generic:Conn_01x02',pair,land,board=False)

    # U1A buffers the unity-gain Sallen-Key network. U1B isolates the reference.
    add('U1','TLV9152IDR',LIB+':TLV9152','EQ_OUT EQ_OUT LP_IN GND MID_RAW EQMID EQMID BENCH_15V',
        'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm','TLV9152IDR','C882649',FILTER)
    terminals(1,'SIGNAL IN','FX_LV_GAIN_OUT GND',AUDIO)
    add('C1','2.2u','Device:C','FX_LV_GAIN_OUT ACIN',LIB+':C_Film_P5_Wide','224CL0045','C47917108',
        note='Do not take the separate part allocated to Reverb C603.')
    for i,nodes in [(1,'BENCH_15V MID_RAW'),(2,'MID_RAW GND')]:r(i,'22k',nodes,'RT0603BRD0722KL','C469656')
    add('C2','47u','Device:C_Polarized','MID_RAW GND','Capacitor_THT:CP_Radial_D6.3mm_P2.50mm','EEUFR1H470','C407950')
    cap(3,'100n','BENCH_15V GND','0805','CC0805KRX7R9BB104','C49678')
    for i,v,n,part,code in [
        (3,'43.2k','ACIN DIV','43K2','C861404'),(4,'5.11k','DIV EQMID','5K11','C705788'),
        (5,'5.49k','DIV SUM_LP','5K49','C861486'),(6,'10k','SUM_LP LP_IN','10K','C95204')]:
        r(i,v,n,'RT0603BRD07'+part+'L',code)
    # Parallel positions are not a bill of materials. Select totals including board stray.
    for i,value in enumerate(('1n','180p','FIT Cf','680p','56p','FIT Cg'),4):
        cap(i,value,'SUM_LP EQ_OUT'if i<7 else 'LP_IN EQMID',
            '0603'if i in (6,9)else '0805',note='C0G. Select and remeasure the installed parallel total.')
    tp(1,'MID','EQMID')
    tp(2,'FILTER','EQ_OUT')
    tp(3,'REF',G)

    # U2 uses the TI left channel in BD mode. Pin 16 SYNC has a deliberate no-connect.
    add('U2','TPA3128D2DAPR',LIB+':TPA3128D2',
        'MODE_BD SDZ FAULTZ GND GND GVDD GVDD GAIN20 GND LINP LINN MUTE GND GND GND - '
        'BENCH_15V BENCH_15V BENCH_15V BSNL OUTNL GND OUTPL BSPL GND BSNR OUTNR GND OUTPR BSPR '
        'BENCH_15V BENCH_15V GND',LIB+':DAP0032_PowerPAD','TPA3128D2DAPR','C473362',BRIDGE,
        note='Bootstrap pairs follow the TI EVM and application schematic. Check Rev. C text conflict.')
    for i,n in [(10,'EQ_OUT LINP'),(11,'GND LINN')]:
        add('C'+str(i),'1.5u','Device:C',n,LIB+':C_Film_P5_Wide','B32529C0155K189','C531128',
            note='Select a pair. Alternate Jimson MEB155J063D01 C434137. Verify lead form independently.')
    cap(12,'1u','GVDD GND','1206','GCM31MR71H105KA55L','C85867')
    r(7,'5.6k','GAIN20 GND','RC0603FR-075K6L','C114627')
    for i,n in [(8,'BENCH_15V MODE_BD'),(9,'BENCH_15V FAULTZ'),(10,'SD_CMD GND'),
                (11,'SD_CMD SDZ'),(13,'BENCH_15V MUTE_CMD'),(14,'MUTE_CMD MUTE')]:
        r(i,'100k',n,'RT0603BRD07100KL','C122538')
    r(12,'33k','SDZ GND','RT0603BRD0733KL','C705768')
    terminals(4,'ENABLE','BENCH_15V SD_CMD',AUDIO)
    terminals(5,'PLAY','MUTE_CMD GND',AUDIO)
    for i,label in [(4,'FAULTZ'),(5,'SDZ'),(6,'MUTE')]:tp(i,label,label)
    # Leave the right outputs unloaded. Each terminates at its own bootstrap.
    for i,suffix in enumerate(('PL','NL','PR','NR'),13):
        cap(i,'220n','BS'+suffix+' OUT'+suffix,'0805','GRM21BR71H224KA01L','C86042')
    for i,net in enumerate(('PL','NL'),1):
        add('L'+str(i),'6.5u','Device:L','OUT'+net+' LO_'+net[0],
            'Inductor_SMD:L_Wuerth_HCI-1050','744325650','C1331073',X,
            note='Screen inductance, resistance and loss at operating bias.')
        cap(i+16,'680n','LO_'+net[0]+' GND','1812','1812B684K251NT','C967615',
            '250 V X7R. Check bias, capacitance and driven ripple. Keep the individual leg values.')
    terminals(3,'LOW WINDING','LO_P LO_N',WIRE)
    terminals(2,'15 V INPUT','BENCH_15V GND',WIRE)
    for i in (19,22):
        cap(i,'820p','BENCH_15V GND','0805','0805CG821J500NT','C1842')
        cap(i+1,'100n','BENCH_15V GND','0805','CC0805KRX7R9BB104','C49678')
        add('C'+str(i+2),'100u','Device:C_Polarized','BENCH_15V GND',
            'Capacitor_THT:CP_Radial_D8.0mm_P3.50mm','EEUFR1H101','C178702',note='Use 3.5 mm lead pitch. Exclude the B suffix.')
    cap(25,'100n','BENCH_15V GND','0805','CC0805KRX7R9BB104','C49678')
    cap(26,'1u','BENCH_15V GND','1206','GCM31MR71H105KA55L','C85867')
    for i in range(1,5):
        add('H'+str(i),'M3','Mechanical:MountingHole',[],'MountingHole:MountingHole_3.2mm_M3',board=False)
    assert len(rows)==59 and len(rows['U2']['pins'])==33
    return rows


def native_map(rows):
    return {r:dict(value=p['value'],device=p['device'],footprint=p['footprint'],fields=p['fields'],
                   pins=p['pins'],pad_only=p['pad_only'])for r,p in rows.items()if not r.startswith('#')}


if __name__=='__main__':
    data=native_map(parts())
    pins=[x for p in data.values()for x in p['pins'].values()]
    assert pins.count('')==1
    print('parts.py',len(data),'references',len(pins),'pins',len(set(pins))-1,'named nets')
