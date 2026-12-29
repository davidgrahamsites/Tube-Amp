"""Reconcile every PowerControl position with the frozen pin map before changing circuits."""
from pin_map import check,data
from contract import Contract

R='Device:R'
C='Device:C'
CP='Device:C_Polarized'
S23='Package_TO_SOT_SMD:SOT-23'
FILM='Renegade_Selected:Yageo_MFR50S_MF0207_P10.16'
SMALL='Resistor_SMD:R_0603_1608Metric'
BYPASS='Capacitor_SMD:C_0805_2012Metric'
DPAIR='Device:D_Dual_Series_AKC'
OLD='C805 C806 R805 R806 R807 R808 R809 R810 R811 R812 U801 U802'


def original(folder):
    fixed=check(folder,'PowerControl')
    src=data(folder,'PowerControl')['parts']
    assert len(src)==123 and not fixed['no_board_location']
    parts={}
    for r,p in src.items():
        d=p['symbol']
        if r.startswith('J'):d=f"Connector_Generic:Conn_01x{len(p['pins']):02}"
        elif r=='RV10':d='Device:R_Potentiometer_Trim'
        elif r.startswith('R'):d=R
        elif r in ['C27','C28','C29','C30','C211']:d=CP
        elif r in ['C12','C13','C25','C26']:d=C
        elif r in ['D3','D4','D5','D6','D7','D205','D207']:d='Device:D'
        elif r in ['D201','D202','D203','D204']:d='Device:D_Schottky_AKA'
        pins={k:('' if n.startswith('unconnected-') else n) for k,n in p['pins'].items()}
        parts[r]=dict(device=d,pins=pins,value=p['value'],footprint=p['footprint'])
    assert {(r,n) for r,p in parts.items() for n,k in p['pins'].items() if not k}=={('U1','10'),('U1','12')}
    c=Contract(parts)
    c.drop(OLD,'Remove both obsolete PA340 LED drives. The isolated return does not use those contacts.')
    c.drop('R35','Do not bypass the cutoff and series feed.')
    c.drop('C505 R506 R507','Use six parallel strings in each preamp heater divider arm.')
    c.drop('D206 D209','Remove the path around the breaker and the unprotected single diode.')
    for h in fixed['members']:
        if h['category']=='mechanical':
            c.add(h['ref'],h['value'],'Mechanical:MountingHole',{},'Retain every support for a separate tool check.',h['footprint'])
    return c


def boundary(c,r,name,signals):
    """Map interface pin numbers without selecting a connector or combining separate harnesses."""
    n=len(signals.split())
    c.add(r,name,f'Connector_Generic:Conn_01x{n:02}',signals,
          'Interface only. Resolve real terminals, cable and protection separately.',external=True)


def controls(c):
    c.replace('U3',device='Renegade_B:TPS389001DSER',value='TPS389001DSER',
        pins={1:'U3_SENSE',2:'GND',3:'MR_N',4:'+5V',5:'RESET_CT',6:'RESET_RAW_N'},
        package='',why='Remap by pin name to the adjustable supervisor. Use a separate DSE carrier.')
    c.replace('C321',value='220n',package='',why='Fit a single timing capacitor on the carrier.')
    for r,value,nets in [('R323','30.1k','+5V U3_SENSE'),('R324','10k','U3_SENSE GND')]:
        c.add(r,value,R,nets,'Set the filtered logic threshold. Check contamination and leakage.',
             'Resistor_SMD:R_0805_2012Metric')
    for r in ('D301','D302','D311','D312'):
        c.replace(r,value='BAT43',why='Identify the clamp by its device name.')
    # A valid permit is required for either relay command. The fixture defaults low.
    for j,(tag,ref,cmd) in enumerate([('CH','R331','CH_Q'),('REV','R341','REV_Q')]):
        out=tag+'_ALLOW'
        gate='U30'+str(j+1)
        c.add(gate,'SN74LVC1G97','Renegade_B:SN74LVC1G97DBVR',f'GND GND {cmd} {out} +5V COIL_PERMIT',
             'Use Schmitt inputs on the slow permit line. Ground B to select AND. Test loss before either supply collapses.',
             'Package_TO_SOT_SMD:SOT-23-6')
        c.add('C35'+str(4+j),'100n',C,'+5V GND','Bypass the gate locally.',BYPASS)
        c.replace(ref,pins={1:out},why='Interpose independent shutdown permission.')
    c.add('R325','22k',R,'COIL_PERMIT GND','Default to relay inhibit on an open permit input.',FILM)
    c.add('R326','22k',R,'COIL_PERMIT GND','Retain one pull-down after a single open. Verify leakage and transition time.',FILM)
    boundary(c,'JC031','Permit','COIL_PERMIT GND')
    c.replace('R341',value='820',pins={2:'REV_BASE'},package=FILM,why='Supply minimum base current at the lowest gate drive.')
    c.replace('R342',value='2.2k',pins={1:'REV_BASE'},package=FILM,why='Discharge the base if gate drive fails.')
    c.replace('Q2',device='Transistor_BJT:MMBT5551L',value='MMBT5551LT1G',pins={1:'REV_BASE'},package=S23,
        why='Use a 160 V NPN transistor. Confirm base, emitter and collector numbering.')
    c.replace('D342',pins={2:'REV_CATCH_A'},why='No unimpeded flyback path at the driver.')
    for r,nets in [('R343','REV_CATCH_A REV_CATCH_B'),('R344','REV_CATCH_B COIL_REV')]:
        c.add(r,'820',R,nets,'Damp coil release. Include the matching pair at K3.',
              'Resistor_SMD:R_1210_3225Metric')
    c.add('D343','SMBJ18A','Device:D_Zener','COIL_REV GND','Use a unidirectional suppressor with its cathode on the collector.','Diode_SMD:D_SMB')
