"""Sample U-turn in an X-Z cross-section. This is a geometry test, not a cable rating."""
from math import pi


def turn(wire, housing_height, limit, space):
    radius = wire["radius"]
    straight = wire["straight"]
    r = wire["od"]/2
    low = wire["exit"]
    high = low+2*radius + wire["rise"]
    envelope = straight+radius+r
    return dict(lead_end=low, upper_center=high, edge_below_main=round(limit-high-r,4),
                top=high+r, span=envelope, free_to_neighbor=round(space-envelope,4),
                nominal_above_plug=round(high-r-housing_height-wire["lift"],4),
                above_plug_before_lift=round(high-r-housing_height,4),
                center_length_through_turn=round(straight+pi*radius+wire["rise"],4))


def section(dims, result):
    wire = dims["wire_example"]
    z = result["trial"]["z"]
    full = result["trial"]["left_full"]["box"]
    g5 = result["trial"]["G"]["J1106"]["box"]
    entry = full[0]
    h = dims["plug_height"]
    start, radius, rise = (wire[k] for k in ("straight","radius","rise"))
    first = entry-start
    left = first-radius
    lower = wire["exit"]
    mid = lower+radius
    upper = mid+rise+radius
    limit = z["limit"]
    lift = wire["lift"]
    path = (f'M{entry} {lower} H{first} A{radius} {radius} 0 0 0 {left} {mid} '
            f'v{rise} A{radius} {radius} 0 0 0 {first} {upper} H258')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="name desc" viewBox="0 0 1060 506">
<title id="name">Cable bend test at full withdrawal</title>
<desc id="desc">A 2.5 mm wire in two 8 mm radius bends passes between the plug and J1106 in this sample cross-section. The assembly needs a physical check.</desc>
<rect width="1060" height="506" fill="#000"/>
<g transform="translate(31 450) scale(8.5 -8.5) translate(-156 0)" fill="none" stroke="#bdd8ec" stroke-width=".22">
<path d="M156 0H274 M156 {z["free"]} H274" stroke-width=".45"/>
<path d="M156 {limit} H274" stroke="#67def9" stroke-dasharray="2 1"/>
<rect x="{g5[0]}" y="0" width="{g5[2]-g5[0]}" height="30.2"/>
<rect x="{entry}" y="{lift}" width="{dims["plug_length"]}" height="{h}"/>
<rect x="{full[2]}" y="0" width="{dims["header_length"]}" height="{dims["header_height"]}"/>
<path d="{path}" stroke-width="{wire["od"]}"/>
<path d="{path}" stroke="#ffcc81" stroke-width="{wire["od"]-.46}"/>
<path d="M{left} {mid}H{first}V{lower}" stroke-dasharray=".7 .5"/>
</g>
<g fill="#f5f9ff" font-family="Arial,sans-serif" font-size="18">
<text x="30" y="33">Lowest Main board tail at 47.20</text>
<text x="30" y="83">Trial limit at 41.70</text>
<text x="300" y="121">Example return bend at {upper:.2f} center height</text>
<text x="487" y="289">1149095</text><text x="452" y="314">Plug just clear</text>
<text x="833" y="329">1716846</text><text x="836" y="354">Header</text>
<text x="80" y="312">J1106</text><text x="229" y="292">R8</text>
<text x="31" y="484">Power board top at 0.00</text>
<text x="1024" y="484" text-anchor="end">X–Z section • mm</text>
</g></svg>
'''

