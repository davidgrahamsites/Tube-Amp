"""Repeat the rated example, calibration and overload with a 744 pF total."""
from unittest.mock import patch
import json,math
from circuit import k, E, strong, trim_at, net
from recipes import get

def run(case):
    p,cf,cg=get('center')
    t=trim_at(p,case,cg,cf)
    d=k.variant(net(p,case,'held',t,cg,cf),12500,'active')
    source=k.SIM/'mable-playing-rating.json'
    a=k.read(source)['runs'][0]['last_four_100ms'][-1]
    assert abs(a['power_W']-25.01404)<1e-4
    jack=a['fundamental_Vpk']['jack_tip']
    tests=[]
    with patch.object(strong,'NODES_ALL', (*strong.NODES_ALL,'port')):
        for amp in (1.35,jack,.1):
            # Reuse the old jack amplitude as a new source, then measure the actual jack.
            row=strong.one(d,1000,600,amp)
            print(case,amp,'tip',row['values']['tip']['fund'],'JR1',row['values']['fx_return']['fund'],
                  'winding RMS',row['values']['port']['fund']/math.sqrt(2),flush=True)
            tests.append(row)
    return dict(label='center',case=case,deck=k.fingerprint(d),trim_ohm=t,source=k.sha(source),
                rows=tests,hardware_verified=False,release=False)


if __name__=='__main__':
    assert __debug__
    for load in k.ENDPOINTS:
        values=run(load)
        (E/('center-'+load+'-playing.json')).write_text(json.dumps(values,indent=1,allow_nan=False)+'\n')
