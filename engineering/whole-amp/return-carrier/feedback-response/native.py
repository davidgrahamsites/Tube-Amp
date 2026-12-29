"""Replay every K AC sweep directly from the sealed K parts and routed pads."""
from bind import readback,check,E
from fixture import h,p,ti


def replay():
    assert check()==h.read(E/'binding.json')
    specs,geometry,_=h.evidence()
    actual,area,pcb=readback(specs,geometry)
    lib,sha=ti.model()
    count=0
    for tag in ('low','high'):
        result=h.read(E/(tag+'.json'))
        assert result['TI']['sha256']==sha
        for row in result['rows']:
            state=tuple(row[k] for k in p.key(p.STATES[0]))
            d=h.fixture(actual,area,state,factors=row['scales'])
            for unit in 'AB':
                assert p.normalize(p.sweep(d,lib,unit))==row['loops'][unit]
                count+=1
            _,_,bias=p.transfer(d,lib)
            assert p.normalize(bias)==row['bias']
        print(tag,count,'cumulative native loop sweeps',flush=True)
    assert count==144
    print('Verified T05-K',pcb)


if __name__=='__main__':
    assert __debug__
    print('feedback-response native.py',flush=True)
    replay()
