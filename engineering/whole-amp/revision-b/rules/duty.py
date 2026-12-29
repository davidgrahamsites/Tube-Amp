"""Current and drop allocations. They screen design options, never release tracks.

All lengths are calculation fixtures. Allocations use a complete series path
from the named source to the named load, including its required return when
specified. No branch receives any budget twice.
"""

# label: (screen A RMS, complete milliohm budget, example unbranched length mm,
#         inherited drawing width mm, description). None indicates a specific hold.
LOADS = {
    'bridge': (1.5,2.9,20,.30,'Bridge segment to D201–D204. Check each winding side and both reservoir leads independently.'),
    'raw': (.6,25,100,.30,'Regulator input and common. Keep charging current off the delivery lead.'),
    'twelve': (.5,25,100,.30,'U4 input pair and series device. Keep the complete hot loss in its headroom model.'),
    'five': (.25,25,100,.30,'U5 path through R803 and R804. Include the series breaker and local filter separately.'),
    'audio': (.1,500,300,.80,'Each audio rail. Check the return separately. Allow 50 mV at 100 mA.'),
    'coil': (.10,250,100,.80,'Both coil wires including return. Isolate contact wiring from coil wiring.'),
    'spring': (.10,250,100,.80,'JR2 pair and U10 bypass loop. Keep JR3 out of this loop.'),
    'pickup': (None,None,None,.30,'JR3 pair and the U11 reference. Test transfer resistance and coupled voltage.'),
    'damper': (None,None,None,.30,'External pair only. Keep the R151 and C151 current off the feedback and speaker return leads.'),
    'kelvin': (None,None,None,.30,'JM037 sense branch only. Keep the separate R151 feed at the transformer. Check loop inductance.'),
    'presence': (None,None,None,.30,'Check control travel, cable capacitance, series isolation and a shorted coupling capacitor.'),
    'red': (.5,200,100,.30,'Each red leg and center tap. Check charging pulse and fusing separately.'),
    'rectifier': (.5,200,100,.30,'Rectified feed. Include both diodes, start network and the full return.'),
    'bulk': (.5,200,100,.30,'Full B+ and choke path. Resolve high current, sensing and discharge branches separately.'),
    'plates': (.10,500,100,.30,'Preamp rail. Recheck feed and disconnect stress. Keep actual signal nodes separate.'),
    'bias': (.10,100,100,.30,'Negative supply and grid feed. Verify the divider reference under fault and leakage.'),
    'elevation': (.10,100,100,.30,'JP009 and JP010 reference arms. Do not run the filament chain through these pads.'),
    'logic': (None,None,None,.30,'Logic, detector or sense signal. Check source limits, return, timing and input leakage.'),
    'graded': (None,None,None,.30,'Grading resistor and capacitor junction. Check leakage, fault and displacement current.'),
    'local': (None,None,None,.30,'Signal or local control. Calculate output drive, capacitive load and each return.'),
    'dry': (None,None,None,.30,'Audio interface. Include startup, coupling failure and connected jack load.'),
    'catch': (None,None,None,.30,'Clamp branch. Use pulse energy, voltage and diode recovery.'),
    'common': (None,None,None,.30,'Separate each return section. Sum simultaneous currents and evaluate mutual impedance.'),
    'dump': (None,None,None,.30,'Transient branch. Check peak, energy, reset and repeat rate.'),
    'discharge': (None,None,None,.30,'Keep the C29 and C30 resistors separate. Check both terminations and the full voltage across an open part.'),
    'sense': (None,None,None,.30,'Separate from the feed. Check the detector error from shared return voltage.'),
    'hvsignal': (None,None,None,.30,'Keep the high-voltage spacing. Calculate signal loading and fault stress individually.'),
    'clamp': (None,None,None,.30,'Review the switched current and recovery interval including any bypass around the clamp.'),
    'return_branch': (None,None,None,.30,'Include pulse current in each reference lead and the external protection paths.'),
}


def duty(board,net,group):
    if net=='OT_4':
        return 'kelvin'
    if board=='power' and net.startswith('BLEED_'):
        return 'discharge'
    if net in ('SCREEN_LIMITED','SCREEN_MON','HREF') or net.startswith('HTR_'):
        return 'sense'
    if group=='plates' and net not in ('B_EARLY','B_PRE'):
        return 'hvsignal'
    if net in ('DRV_FB','U6_JOIN','BRK_RTN','U4_SET','FIVE_SAMPLE'):
        return 'sense'
    if net in ('REV_CATCH_A','REV_CATCH_B','CATCH_MID','CATCH_TOP','COIL_REV'):
        return 'clamp'
    if net=='NEG_RETURN':
        return 'return_branch'
    if board=='power' and net=='+12V':
        return 'twelve'
    return group
