"""Build independent contact and optical-shunt schedules from solved coil and LED currents."""
from control import POLES, crossings, pwl


# The slow release bounce, pole skew, dropout fractions and intermediate bounce pattern are assumptions.
RELAY = {'fast': (.35, .60, .0003, .0003, .0002, .0005, 0),
         'mean': (.55, .25, .0008, .0008, .0005, .0035, .0001),
         'slow': (.75, .05, .003, .0015, .0015, .007, .0003)}
OPTICAL = {'typical': (1., .0014, .0013, .0002, .0001, .003, 150e-12, 1e9),
           'slow': (2.5, .003, .0004, .001, .0003, .010, 300e-12, 6e6)}


def command(up, start, reversal=None):
    a,b = int(not up),int(up)
    pts = [(0,a),(start,a),(start+1e-6,b)]
    if reversal:
        pts += [(start+reversal,b),(start+reversal+1e-6,a)]
    return pwl(pts)


def contacts(t, coil, profile):
    pick, drop, travel, gap, bounce_on, bounce_off, skew = RELAY[profile]
    state = coil[0] > .0125 * (pick+drop)/2
    waves = {(bus,ch): [(0., int((ch=='dirty')==state))] for bus in POLES for ch in ('clean','dirty')}
    changes = [(v,True) for v in crossings(t,coil,.0125*pick,True)]
    changes += [(v,False) for v in crossings(t,coil,.0125*drop,False)]
    for at, operated in sorted(changes):
        if operated==state:
            continue
        state = operated
        new,old = ('dirty','clean') if operated else ('clean','dirty')
        for bus in POLES:
            first = at+travel+(skew if bus=='normal' else 0)
            for ch in ('clean','dirty'):
                waves[bus,ch] = [p for p in waves[bus,ch] if p[0]<=first]
            waves[bus,old].append((first,0))
            bounce = bounce_on if operated else bounce_off
            for portion, closed in [(0,1),(.10,0),(.30,1),(.45,0),(.65,1),(.80,0),(1,1)]:
                waves[bus,new].append((first+gap+portion*bounce,closed))
    controls,edges = [],[]
    for (bus,ch),wave in waves.items():
        pin=POLES[bus][ch]
        points=[wave[0]]
        for at,closed in wave[1:]:
            if closed==points[-1][1]:
                continue
            edges.append(at)
            points.extend([(at,1-closed),(at+1e-7,closed)])
        controls.append(f'Vctrl_p{pin} ctrl_p{pin} 0 '+pwl(points))
    return controls, sorted(edges)


def optical(t, led, profile):
    ron, high, low, close_delay, close_slope, open_slope, capacitance, off = OPTICAL[profile]
    # A dark LED closes the shunt. Force the full endpoint after the specified delay and slope.
    dark = crossings(t,led,low,False)
    light = crossings(t,led,high,True)
    initial = float(led[0] < low)
    events = [(v,1.) for v in dark]+[(v,0.) for v in light]
    points = [(0.,initial)]
    for at, target in sorted(events):
        # A command reversal can interrupt a transition already in progress.
        if at < points[-1][0]:
            from numpy import interp
            value = float(interp(at,*zip(*points)))
            points = [p for p in points if p[0]<at]+[(at,value)]
        current=points[-1][1]
        if current==target:
            continue
        start=at+(close_delay if target else 0)
        if start>points[-1][0]:
            points.append((start,current))
        points.append((start+abs(target-current)*(close_slope if target else open_slope),target))
    return points
