"""Shift the dielectric gap, coating and permittivity together on independent grids."""
import json,sys
from pathlib import Path
from unittest.mock import patch
import matrix as m

SENSE={
 'lighter':m.Medium(gap=.22,er=4.),
 'heavier':m.Medium(gap=.18,er=5.,cap=.01,coating_er=3.3)
}
TRIAL={f'{k}-{tag}':(pitch,offset,medium,False)
       for k,medium in SENSE.items() for tag,pitch,offset in
       [('middle',.05,m.A),('first',.025,m.A),('second',.025,m.B)]}
CODE=m.native.sha(Path(__file__))


def verify(folder,key):
    f=folder/'t05-stress'/'t05-field'/(key+'.json')
    obj=json.loads(f.read_text())
    h,shift,med,_=TRIAL[key]
    assert obj['sources']==m.scope() and obj['case']==key
    assert obj['medium']==m.asdict(med) and not obj['release'] and not obj['physical_measurement']
    assert obj['grid']['pitch_mm']==h and obj['grid']['shift_cells']==list(shift)
    assert obj['grid']['plane_covers_window'] and obj['max_reciprocity_pF']<1.e-7
    for k in m.PORTS:
        t=obj['rows'][k]
        assert t['relative_residual']<5e-10 and t['charge_error_pF']<1.e-7
    return obj


if __name__=='__main__':
    assert __debug__
    folder=Path(sys.argv[1])
    if '--check' not in sys.argv:
        (folder/'t05-stress').mkdir(exist_ok=True)
        with patch.dict(m.CASES,TRIAL,clear=True):
            m.main(folder/'t05-stress',list(TRIAL))
    assert CODE==m.native.sha(Path(__file__))
    for key in TRIAL:
        d=verify(folder,key)
        print('stress.py verified',key,d['rows']['LP_IN']['self_pF'],flush=True)
