"""Keep the Alpha solder lug order separate from the circuit slot order.

The manufacturer front view is from the shaft side, lugs down, shaft at CCW.
Do not rely on that left-right order when looking at the solder side.
"""
ALPHA='https://www.taiwanalpha.com/downloads?id=104&target=products#page=2'
SHAFT={1:'CCW',2:'Wiper',3:'CW'}
# Each value lists Alpha physical lugs reached from slots 1, 2, and 3.
LUGS={f'RV{i}':(3,2,1) for i in (1,2,3,4,5,6,8,9)}
LUGS['RV7']=(1,2,3)
LUGS['RV602']=(1,2,3)
PANEL=['CTRL_RETURN','PANEL_WIPER','VREF5']
EXPECTED={
    # Required nets in the physical order CCW, wiper, CW
    'RV1':('CL_BASS_TOP','CL_TREBLE_W','CL_TREBLE_TOP'),
    'RV2':('CL_BASS_BOTTOM','CL_BASS_TOP','CL_BASS_TOP'),
    'RV3':('GND','CL_G2','CL_TREBLE_W'),
    'RV4':('GND','DR_GAIN_W','DR_GAIN_TOP'),
    'RV5':('DR_BASS_TOP','DR_TREBLE_W','DR_TREBLE_TOP'),
    'RV6':('DR_BASS_BOTTOM','DR_BASS_TOP','DR_BASS_TOP'),
    'RV7':('DR_BASS_BOTTOM','GND','GND'),
    'RV8':('GND','DIRTY_OUT','DR_TREBLE_W'),
    'RV9':('GND','GND','PRES_TOP'),
    'RV602':('CTRL_RETURN','PANEL_WIPER','VREF5')}


def ends(ref,slots):
    order=LUGS[ref]
    if sorted(order)!=[1,2,3] or len(slots)!=3:
        raise ValueError((order,slots))
    nets=tuple(slots[order.index(i)] for i in (1,2,3))
    if nets!=EXPECTED[ref]:raise ValueError((ref,slots,order,nets))
    return [f'{ref} Alpha lug {n} ({SHAFT[n]})' for n in order]
