"""CB-062. Test alternative 400 V Coilcraft winding values at the wider resistance tolerance."""
from itertools import product
import json
from math import pi
import multiprocessing
import sys
from unittest.mock import patch

import crossed_filter_search as search
import rail_winding_audio as original
import receiver_tolerances as receiver

OPTIONS={'395':('MSS1210H-395KED',.0039,3.00,.58e6),
         '475':original.COILS[0],'825':('MSS1210H-825KED',.0082,6.33,.41e6),
         '106':original.COILS[1]}


def specification(pair):
    return dict(taps=['mid'],coils=[dict(part=name,L=L,dcr=R,cw_pF=1e12/(L*(2*pi*f)**2),rated_V=400)
               for name,L,R,f in (OPTIONS[k] for k in pair)])


def run(job):
    args,pair=job
    spec=specification(pair)
    with patch.object(original,'SPEC',spec),patch.object(receiver,'COILS',tuple(c['L'] for c in spec['coils'])):
        return dict(search.run(args),winding_codes=pair)


if __name__=='__main__':
    probes=[((500,150,True),-1,(1,1,1,1)),((0,30,False),1,(-1,-1,1,1)),
            ((0,30,False),1,(-1,-1,-1,-1)),((500,30,False),1,(-1,-1,-1,-1)),
            ((500,30,False),1,(-1,-1,1,1)),((0,150,False),-1,(1,1,1,1))]
    parts=product((470,560,620,680),(82,150),(82,100),(680,))
    jobs=[((*sys.argv[1:3],p,*probe),pair) for p,probe,pair in product(parts,probes,
                product(('395','475'),('825','106')))]
    with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=18) as pool:
        rows=pool.map(run,jobs,chunksize=3)
    (receiver.gain.MODULE/'results/winding-centering.json').write_text(json.dumps(dict(rows=rows),separators=(',',':'))+'\n')
