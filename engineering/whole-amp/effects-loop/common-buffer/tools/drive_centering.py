"""CB-061. Center source resistance on crossed load corners with two manufacturable error budgets."""
from itertools import product
import json
import multiprocessing
import sys
from unittest.mock import patch

import crossed_filter_search as search
import four_resistor_receiver as four


def run(job):
    args,nominal,error=job
    limits=(nominal*(1-error),nominal*(1+error))
    with patch.object(search,'LIMITS',limits):
        return dict(search.run(args),nominal_ohm=nominal,total_resistance_error=error)


if __name__=='__main__':
    sic,diode=sys.argv[1:3]
    jobs=[]
    for nominal,error,parts in product((2724,2780,2820,2860,2900,2940),(.01,.015),
                 ((560,150,100,680),(620,150,82,680),(620,82,100,680),(680,82,100,680))):
        for h,c,hot,d,caps in [(500,150,True,-1,(1,1,1,1)),(0,30,False,1,(-1,-1,1,1)),
                (0,30,False,1,(-1,-1,-1,-1)),(500,30,False,1,(-1,-1,-1,-1)),
                (500,30,False,1,(-1,-1,1,1)),(0,150,False,-1,(1,1,1,1))]:
            jobs.append(((sic,diode,parts,(h,c,hot),d,caps),nominal,error))
    with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=18) as pool:
        rows=pool.map(run,jobs,chunksize=3)
    (four.receiver.gain.MODULE/'results/drive-centering.json').write_text(json.dumps(dict(rows=rows),separators=(',',':'))+'\n')
