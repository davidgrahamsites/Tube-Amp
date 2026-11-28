"""CB-093. Compare surviving precision divider elements at normal line and after a short."""
from itertools import product
import json

from output_thermal_budget import RESULTS
from raw_window import run


def stress(rail, count, ohms, error):
    # One selected survivor may shift opposite all others. Ground the bottom of the
    # series string. This also covers a shorted lower arm and bounds each survivor.
    rows = []
    for selected, others in product((1-error, 1+error), repeat=2):
        current = rail/(ohms*(selected+(count-1)*others))
        rows.append((current*ohms*selected, current**2*ohms*selected))
    return dict(live_elements=count, raw_V=rail, max_V=max(v for v,_ in rows),
                max_W=max(w for _,w in rows))


if __name__ == '__main__':
    designs = []
    for elements, ohms in [(4,115000),(8,57600)]:
        rows = [stress(rail,n,ohms,.003) for rail,n in product((450,550),(elements,elements-1))]
        designs.append(dict(elements=elements,element_ohm=ohms,stress=rows))
    result = dict(candidate_order_code='PTF6557K600AZEK',element_rating_W_at_85C=.25,
                  element_limit_V=500,designs=designs,window=run(57600,8,(.997,1.003)))
    (RESULTS/'raw-divider-parts.json').write_text(json.dumps(result,indent=1)+'\n')
