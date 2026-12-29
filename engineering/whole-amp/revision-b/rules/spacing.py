"""Propose routing exclusions without creating any board rules.

Assumptions for schematic and part screening. Numeric rows are study floors.
No path earns safety isolation. Use a separate product safety review.
"""

# Absolute RMS assumptions are engineering envelopes, not predictions.
# Vpk includes the repetitive waveform only. Impulse is a separate input.
# A floor follows a net even if both voltages are small.
# The red conductors are opposite ends of one center-tapped winding.
# B_RECT and the two diode junctions are kept distinct.
RED = 629.2*1.02*1.10
LEVELS = {
    # Key: (RMS budget, absolute repetitive peak budget, air mm, surface mm)
    'process': (30,60,.25,.25),
    'return': (0,0,.25,.25),
    'catch': (30,60,.64,.64),
    'dry': (200,300,2.5,4),
    'bias': (150,200,2.5,4),
    'plates': (400,500,5.5,5.5),
    'elevation': (350,400,5.5,5.5),
    'red': (RED/2,RED/2*2**.5,5.5,5.5),
    'bulk': (600,600,5.5,8),
    'mid': (600,600,5.5,8),
}


def level(path,name):
    if name in ('HV_MID_A','HV_MID_B'):
        return 'mid'
    if name in ('GND','DRIVE_REF','PICKUP_REF'):
        return 'return'
    if name.startswith(('REV_CATCH','CATCH_')) or name=='COIL_REV':
        return 'catch'
    return dict(graded='plates',plates='plates',bulk='bulk',rectifier='bulk',
        elevation='elevation',red='red',dry='dry',bias='bias',catch='catch').get(path,'process')


def pair(a,b):
    # Allocate a deliberately loose sum of absolute RMS and peak budgets.
    # If that sum exceeds the tabulated screens, retain a floor and stop.
    av,ap,x,y = LEVELS[a]
    bv,bp,u,v = LEVELS[b]
    rms = av+bv
    pk = ap+bp
    air = max(x,u)
    surface = max(y,v,air)
    key = 'process'
    if air >= 2.5:
        key = 'review'
        # Conditional PD2, group III basis. Round up to a published point.
        if rms > 1000:
            key = 'outside'
        surface=max(surface,4 if rms<=400 else 8 if rms<=800 else 10)
    return dict(air_mm=air,surface_mm=surface,screen=key,
                combined_RMS_V=rms,combined_peak_V=pk)


def geometry_gap(a,b):
    """Distance of two orthogonal rounded rectangles in a common plane."""
    x,y,w,h,r = a
    u,v,g,k,s = b
    dx = max(0,abs(x-u)-(w+g)/2+r+s)
    dy = max(0,abs(y-v)-(h+k)/2+r+s)
    return round(max(0,(dx*dx+dy*dy)**.5-r-s),6)
