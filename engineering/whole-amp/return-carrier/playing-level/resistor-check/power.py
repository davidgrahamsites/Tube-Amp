"""Static stress envelope for the three Main gain resistors."""
from itertools import product


def limits(parts, copper):
    # Ignore RV901 to bound chain current. The open and short limits
    # separately cover a broken wiper and a return tied to ground.
    values = [int(row['ohm']) for row in parts.values()]
    cases = list(product((0.9975, 1.0025), repeat=3))
    result = {}
    rail = 15.0
    for i, (ref, part) in enumerate(parts.items()):
        land = copper[ref]
        gap = land['pitch_mm'] - land['length_mm']
        span = land['pitch_mm'] + land['length_mm']
        near = float(part['length_mm']) - float(part['length_tolerance_mm'])
        far = float(part['length_mm']) + float(part['length_tolerance_mm'])
        center_overlap = min((near-gap)/2, float(part['min_terminal_mm']))
        toe = (span-far)/2
        side = (land['width_mm']-float(part['width_mm'])-float(part['width_tolerance_mm']))/2
        assert min(center_overlap, toe, side) > 0
        allowed = int(part['catalog_mW'])*min(1.0, (155-85)/(155-int(part['rated_C'])))
        # A direct +15 V to -15 V fault across R909 requires two displaced
        # nodes. R909 normally returns to ground through RV901. Even with
        # FX_TRIM pinned to one rail, the 38.2k feedback pair remains in series.
        stress = rail if i == 0 else 2*rail
        rmin = values[i]*0.9975
        bound = 1000*stress**2/rmin
        chain = [a*b for a,b in zip(values,[0.9975]*3)]
        usual = 1000*(rail/sum(chain))**2*values[i]*1.0025
        # Independent controls. Check tolerance endpoints with each one
        # shorted resistor. Include the intact circuit as a separate row.
        checks = []
        for scale in cases:
            resistors = [a*b for a,b in zip(values, scale)]
            for short in (None,0,1,2):
                live = [0 if k==short else r for k,r in enumerate(resistors)]
                watts = 1000 * (rail/sum(live))**2 * live[i]
                if short is None:
                    assert watts <= usual
                checks.append(watts)
        assert max(checks) < bound < allowed and stress <= int(part['max_V'])
        result[ref] = {
            'body_end_overlap_mm':round(center_overlap,4), 'toe_mm':round(toe,4),
            'side_mm':round(side,4), 'gap_mm':round(gap,4), 'allowed_85C_mW':round(allowed,5),
            'chain_mW':round(usual,6), 'intact_and_short_cases':len(checks),
            'intact_or_one_short_max_mW':round(max(checks),6),
            'envelope_V':stress, 'envelope_mW':round(bound,5),
            'margin_mW':round(allowed-bound,5),
            'thermal_limit_V':round((allowed*rmin/1000)**0.5,5)}
    outside = 1000*(2*rail)**2/(values[0]*0.9975)
    assert outside > result['R909']['allowed_85C_mW']
    return {'resistors':result, 'two_rail_R909_excluded_mW':round(outside,5)}
