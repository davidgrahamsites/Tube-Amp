"""CB-048. Screen passive filter values against the two limiting coupled-band corners."""
from itertools import product
from unittest.mock import patch
import json
import multiprocessing
import re
import sys
from loaded_audio_band import run,gain


def trial(settings):
    sic,diode,entry,mid,end,feedback,hot,*limits=settings
    cap_tolerance,ratio_tolerance=limits or (.023,.001)
    polarity=-1 if hot else 1
    # Oppose the divider arms. Use the earlier thermal/tolerance budget for the three caps.
    cap_scale=1+cap_tolerance if hot else 1-cap_tolerance
    load=gain._load
    def circuit(net):
        parts=(('CENTRY8',entry*cap_scale,'p'),('CMID8',mid*cap_scale,'p'),('CLOCAL8',end*cap_scale,'p'),
               ('RLOW2',feedback*(1+ratio_tolerance*polarity),''),('RLOW1',10000*(1-ratio_tolerance*polarity),''),
               ('RF1',24000*(1+ratio_tolerance*polarity),''),('RF2',24000*(1+ratio_tolerance*polarity),''),
               ('RG',2000*(1-ratio_tolerance*polarity),''))
        for name,value,unit in parts:
            net,count=re.subn(rf'(?m)^({name} \S+ \S+) \S+$',lambda m:f'{m[1]} {value}{unit}',net)
            assert count==1,name
        load(net)
    with patch.object(gain,'_load',circuit):
        result=run((sic,diode,(.1,.1) if hot else (20,20),680*567.3/560,
                    4559 if hot else 4841,hot,1.,2.16 if hot else 2.04))
    return dict(result,entry_pF=entry,middle_pF=mid,local_pF=end,feedback_ohm=feedback,
                divider_error_sign=polarity,divider_arm_tolerance=ratio_tolerance,filter_cap_scale=cap_scale)


if __name__=='__main__':
    jobs=product([sys.argv[1]],[sys.argv[2]],(390,470,510,560,620),(100,150,220),(82,120),(39000,39200),(False,True))
    output='filter-balance'
    if '--precision' in sys.argv:
        output='filter-balance-precision'
        jobs=[(sys.argv[1],sys.argv[2],*values,feedback,hot,.013,tol)
              for values,feedback,hot,tol in product(((620,100,82),(560,150,82),(560,150,120)),
                  (39000,39100,39200,39249),(False,True),(.0004,.001))]
    with multiprocessing.get_context('spawn').Pool(2,maxtasksperchild=8) as pool:
        rows=pool.map(trial,jobs,chunksize=1)
    (gain.MODULE/'results'/f'{output}.json').write_text(json.dumps(dict(rows=rows),indent=1,default=float)+'\n')
