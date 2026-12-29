"""Fit the physical charging parts separately from the control allowances."""
from geometry import spans
from component_fit import center

def orient(region,xyz):
    # Match the physical length, width and height to the three available spans.
    order=sorted(range(3),key=lambda i:spans(region)[i])
    physical=[0.]*3
    for axis,length in zip(order,sorted(xyz)):
        physical[axis]=length
    return physical

def check(plan):
    q=plan['boxes']
    parts={}
    for i in range(1,9):
        resistor=i<=5
        k=f'rh{i}' if resistor else f'kt{i-5}'
        # TR100. Allow the full lead projection. Reserve the first 3.2 mm
        # below the 67 body for the pins, including any support board.
        basic=[16.01,5.21,20.95+15.75] if resistor else [58.4,12.6,14.5+3.2]
        size=orient(q[k],basic)
        free=[s-d for s,d in zip(spans(q[k]),size)]
        assert min(free)>=2.29
        parts[k]=dict(drawing=basic,oriented=size,margin=free,block=center(q[k],size),
                      family='Viking TR100' if resistor else 'Pickering 67-1-A-12/4D',
                      position='resistor' if resistor else 'relay',value_ohm=(180 if i==5 else 340) if resistor else None)
    return dict(parts=parts,terminal_qualified=False,thermal=False,support_verified=False)
