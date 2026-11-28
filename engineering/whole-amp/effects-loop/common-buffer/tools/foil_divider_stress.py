"""CB-072. Read voltage and real power at each feedback resistor in the protected PA deck."""
from itertools import product
import json
import multiprocessing
import sys
from unittest.mock import patch
import numpy as np

from centered_gain import PAIR,PARTS
from four_resistor_receiver import LIMITS
from output_resistor_heat import deck
from output_thermal_budget import RESULTS
from receiver_tolerances import gain
from winding_centering import specification,original

PART_LIST=[('RLOW1','invlow','0',10000),('RLOW2a','low','lowfbmid',18200),
           ('RLOW2b','lowfbmid','invlow',20000),('RF1','preout','rfmid',24000),
           ('RF2','rfmid','minus',24000),('RG','minus','cg',2000)]


def run(job):
    sic,diode,r,location,frequency=job
    with patch.object(original,'SPEC',specification(PAIR)):
        source=deck(sic,diode,r,PARTS[3],120,location,320,frequency,input_caps=(470,82))
    line='RLOW2 low invlow 38200'
    assert source.splitlines().count(line)==1
    source=source.replace(line,'RLOW2a low lowfbmid 18200\nRLOW2b lowfbmid invlow 20000')
    nodes=sorted({n for _,a,b,_ in PART_LIST for n in (a,b) if n!='0'})
    gain.sp.load(source)
    gain.sp.cmd('op')
    gain.sp.cmd('save '+' '.join(f'v({n})' for n in nodes))
    stop=40/frequency
    step=1/(320*frequency)
    gain.sp.cmd(f'tran {step} {stop} 0 {step}')
    t=np.asarray(gain.sp.vector('time'))
    assert t[-1]>=stop*(1-1e-8)
    grid=np.linspace(stop-10/frequency,stop,4096,endpoint=False)
    data={n:np.interp(grid,t,gain.sp.vector(f'v({n})')) for n in nodes}
    data['0']=0.
    rating=[]
    for name,a,b,ohm in PART_LIST:
        drop=data[a]-data[b]
        rating.append(dict(element=name,resistance_ohm=ohm,peak_V=float(max(abs(drop))),mean_W=float(np.mean(drop**2/ohm))))
    gain.sp.cmd('destroy all')
    return dict(location=location,RISO_ohm=r,frequency_Hz=frequency,parts=rating)


if __name__=='__main__':
    jobs=product([sys.argv[1]],[sys.argv[2]],LIMITS,('loaded','port','mixer'),(20,1000,20000))
    with multiprocessing.get_context('spawn').Pool(3,maxtasksperchild=1) as pool:
        rows=pool.map(run,jobs,chunksize=1)
    (RESULTS/'foil-divider-stress.json').write_text(json.dumps(dict(rail_V=320,rows=rows),indent=1)+'\n')
