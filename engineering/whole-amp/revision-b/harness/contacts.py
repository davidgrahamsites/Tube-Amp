"""Current contact order. Read pin numbers, never the order of an XML iterator."""

# Key, expected net list, port type, wire ends in pin order.
PORTS={
 'JM036':('MIX_OUT GND -','G3','JR5.1|JR5.2|No terminal'),
 'JM901':('PA_RETURN_TO_MIX GND','G2','JR1.1|JR1.2'),
 'JM902':('PEDAL_SEND GND PEDAL_NORMAL GND PEDAL_RETURN','X5',
          'J3 tip|J3 sleeve via send shield|J4 tip normal|J4 sleeve via return shield|J4 tip'),
 'JM903':('+15V GND -15V','X3','JC002 branch|JC010 branch|JC003 branch'),
 'JM906':('FX_LV_GAIN_OUT GND','X2','Filter input before bridge|Filter source return'),
 'JM907':('PA_RETURN_TO_MIX GND','G2','Protected return after step-up and both mutes|Secondary return only'),
 'JR1':('PA_RETURN_TO_MIX GND','G2','JM901.1|JM901.2'),
 'JR2':('TANK_IN DRIVE_REF','EH2','White IN center|White IN sleeve'),
 'JR3':('TANK_OUT PICKUP_REF','PH2','Red OUT center|Red OUT sleeve'),
 'JR5':('MIX_OUT GND -','G3','JM036.1|JM036.2|No terminal'),
 'JR6':('+15V GND -15V +12V COIL_REV','ML5',
        'JC002 branch|JC010 branch|JC003 branch|JC001 branch|JC007'),
 'JR7':('VREF5 GND WET_PWM WET_ENABLE','PH4',
        'Wet controller 5 V reference|Wet controller return|Level duty command|Independent permission'),
 'JC021':('CTRL_RAW CTRL_AC2 BRIDGE_POS CTRL_AC1 BRIDGE_NEG','C5',
          'Bank positive load lead|AUX yellow through protection|Bank positive charge lead|AUX black through protection|Bank negative charge lead'),
 'JC022':('GND NEG_RAW','VH2','Bank midpoint load return|Bank negative load lead'),
 'JC023':('PEDAL_CH GND','PH2','J2 tip|J2 sleeve at independent tail'),
 'JC024':('BTN_CH GND','X2','SW1 button|SW1 return'),
 'JC025':('PEDAL_REV GND','PH2','J2 ring|J2 sleeve at independent tail'),
 'JC026':('BTN_REV GND','X2','SW2 button|SW2 return'),
 'JC031':('COIL_PERMIT GND','PH2','Independent supervisor permit|Supervisor return'),
 'JC032':('CTRL_RAW GND','VH2','12 V branch cutoff input|Cutoff reference'),
 'JC033':('U4_SAFE GND','VH2','12 V branch cutoff output|Cutoff return'),
 'JC034':('U4_ENABLE +12V GND','X3','Detector A inhibit|Detector A 12 V pickup|Detector A return'),
 'JP020':('B_SCREEN','G2','Protected preamp source'),
 'JP021':('B_PRE','G2','Protected preamp output'),
 'JP022':('B_SCREEN','G3','Screen regulator input'),
 'JP023':('SCREEN_LIMITED SCREEN_MON','G3','Screen output before R41 and R42|Cathode side of both screen monitor diodes'),
 'JP024':('B_RAW B_SCREEN SCREEN_LIMITED SCREEN_MON B_PRE B_EARLY','G6','Monitor A raw|A screen input|A regulated screen|A screen hold|A preamp|A early'),
 'JP025':('B_RAW B_SCREEN SCREEN_LIMITED SCREEN_MON B_PRE B_EARLY','G6','Monitor B raw|B screen input|B regulated screen|B screen hold|B preamp|B early'),
 'JP026':('BIAS_START GND','G2','Independent negative start source|Start return'),
 'JP027':('BIAS_ADJ BIAS_OUT BIAS_STORE','G3','Bias detector before steering|Detector at the grid feed|Detector at negative storage')}

# Assign contact slots to legacy labels or signal names for an engineering study.
# Several symbols describe functions only. Their rows share one physical candidate.
TRIAL={
 'V1':('G6','JM011 JM008 JM009 JM012 JM007 JM010','Socket pins 1, 2, 3, 6, 7, 8'),
 'V2':('G6','JM027 JM023 JM024 JM028 JM019 JM025','Socket pins 1, 2, 3, 6, 7, 8'),
 'V3':('G6','JM029 JM020 JM026 B_PRE - JM018','Socket pins 1, 2, 3, 6, empty, 8. Bridge 1 to 7 at the socket.'),
 'V4':('G6','JM041 JM038 JM040 JM042 JM039 -','Socket pins 1, 2, 3, 6, 7, empty. Bridge 3 to 8 at the socket.'),
 'M-coil':('X2','JM001 JM014','Mate to the relay branch at C-coil.'),
 'M-grid':('G4','JM002 JM033 - JM034','Bias, grid A, empty, grid B. Check each bias feed.'),
 'M-feed':('G2','JM003 JM004','Key to P-feed. Feed the V3 branch from B_PRE.'),
 'M-in':('G2','JM035 GND','J1 tip, quiet sleeve and break return'),
 'M-ref':('G2','JM032 -','Sole signal-to-chassis link through GB1. No safety current.'),
 'M-fb':('G2','JM037 GND','Green sense lead, black return reference. Check shared return voltages.'),
 'C-coil':('X3','JC001 JC006 JC007','Branch +12 V in a supported splice. Keep the two coil returns separate.'),
 'C-rails':('X3','JC002 JC010 JC003','Use separate insulated branch splices to JR6 and JM903.'),
 'C-reset':('X2','JC011 GND','SW3 and logic return'),
 'P-bias':('G4','JP001 - JP002 -','T1 bias tap and protected grid supply. No direct jumper.'),
 'P-feed':('G2','JP003 JP004','To M-feed. Keep the two feeds distinct.'),
 'P-raw':('G5','JP006 - JP005 - JP007','Rectifier, empty, reservoir, empty, choke output.'),
 'P-ct':('G2','JP008 -','Center tap at the reservoir return. Verify pulse duty.'),
 'P-heat':('G2','JP009 JP010','Two reference tails to the isolated 12.6 V pair'),
 'P-hv':('HV2','JP011 JP012','T1 red pair. Reject 630 V connectors here.')}

GROUPS=[
 ('P-preamp','G2','JP020 JP021','Series preamp feed. Check the cutoff circuit.'),
 ('P-screen','G3','JP022 JP023','Regulator input, limited screen, monitor. Keep the three separate.')]
