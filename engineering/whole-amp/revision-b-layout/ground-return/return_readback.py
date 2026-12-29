"""Read every pad and contact on the independent ground trial with the KiCad interpreter."""
from pathlib import Path
from unittest.mock import patch
import sys
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
sys.path.insert(0,str(L/'film-heat'))
import film_source as prev
from film_source import read,sha,publish
import native_readback as native
PROJECT=E/'project.json'
ROOT=L/'ground-review'
TARGET=ROOT/prev.PCB


def verify():
    prev.inspect()
    report=read(PROJECT)
    assert sha(prev.TARGET)==report['parent'] and sha(TARGET)==report['candidate'][str(prev.PCB)]
    assert all(sha(ROOT/k)==v for k,v in report['candidate'].items())
    assert all(sha(L/k)==v for k,v in report['factory'].items())
    signed=dict(boards={'power':report['readback']})
    with patch.multiple(native,COUNT={'power':(215,574,546,24,1097,77,5,8)},MATED=ROOT,
         SIGNED=PROJECT,SOURCE={'power':prev.E},POWER=prev.PROJECT,AUDIT=prev.PINS,
         assignments=lambda *args:{}):
        data=native.inspect('power',signed)
    geo=data['power-geometry']
    assert geo['parts']==read(prev.GEOMETRY)['parts']and geo['internal_cuts']==17
    geo.update(contours_from=str(TARGET.relative_to(L)))
    audit=data['power-audit']
    audit['inputs'].update({str(p.relative_to(L)):sha(p)for p in [Path(__file__),prev.HERE/'film_source.py']})
    return data


if __name__=='__main__':
    assert __debug__
    for k,d in verify().items():
        publish(E/(k+'.json'),d,'--check'in sys.argv)
    print('return_readback.py',sha(TARGET))
