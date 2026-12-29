"""Use rigid orientations of the upright Reverb board before grouping the thermal exchange patches."""
from contextlib import contextmanager
from unittest.mock import patch
from pathlib import Path
import numpy as np
from board_paths import L,read
import exchange
SETTINGS=L/'fit/trial.json'
POSES={'raised':(1,1,8.45),'upright':(1,1,6.),'turned':(-1,-1,6.),'legacy':(1,-1,6.)}
DIMS=(100.,72.)


def available(label):
    if label in POSES:return True
    if not label.startswith('rear-'):return False
    try:
        value=float(label[5:])
    except ValueError:return False
    return 0.<value<=17. and str(f'{value:g}')==label[5:]


def pose(label):
    trial=read(SETTINGS)
    assert trial['reverb']==[9.75,4.,6.] and trial['thickness']==1.6
    assert read(exchange.E/'fit.json')['settings']['reverb']==trial['reverb']
    u,v,_=trial['reverb']
    assert available(label)
    travel=float(label[5:])if label.startswith('rear-')else 0.
    v+=travel
    a,b,h=POSES['raised'if travel else label]
    rot=np.array([[0.,0.,1.],[a,0.,0.],[0.,b,0.]])
    normal=np.array([1.,0.,0.])
    det=float(np.linalg.det(rot))
    assert np.array_equal(rot.T@rot,np.eye(3))
    assert det==(-1 if label=='legacy'else 1) and np.array_equal(rot[:,2],normal)
    zero=[u,v+(DIMS[0]if a<0 else 0.),h+(DIMS[1]if b<0 else 0.)]
    return dict(tag=label,rigid=det==1,determinant=det,rear_shift_mm=travel,rotation=rot.tolist(),origin_mm=zero,bottom_mm=h)


def project(local,spec):
    return np.asarray(local)@np.asarray(spec['rotation']).T+spec['origin_mm']


@contextmanager
def orient(label):
    spec=pose(label)
    divide=exchange.divide
    count=[]
    def apply(xyz,areas,index,direction,name,h):
        if name in ('reverb.front','reverb.rear'):
            assert tuple(direction)==((1,0,0)if name=='reverb.front'else(-1,0,0))
            x,y,z=xyz.transpose(2,0,1)
            local=np.stack((y-4.,78.-z,x-9.75),axis=-1)
            assert np.allclose(local[:,:,2],0. if name=='reverb.front'else -1.6)
            assert np.allclose(project(local,pose('legacy')),xyz,rtol=0.,atol=1.e-10)
            xyz=project(local,spec)
            assert np.all(xyz[:,:,0]==x)
            lo=4.+spec['rear_shift_mm']
            assert xyz[:,:,1].min()>=lo and xyz[:,:,1].max()<=lo+100.
            assert xyz[:,:,2].min()>=spec['bottom_mm']and xyz[:,:,2].max()<=spec['bottom_mm']+72.
            count.append(name)
        return divide(xyz,areas,index,direction,name,h)
    with patch.object(exchange,'divide',apply):yield spec
    assert count==['reverb.front','reverb.rear'],count


if __name__=='__main__':
    for label in (*POSES,'rear-7'):
        screen=pose(label)
        deck=project(np.array([[21.805,64.5,0.],[47.015,66.,0.],[0.,0.,0.],[100.,72.,0.]]),screen)
        print('reverb_pose.py',label,screen['determinant'],np.round(deck[:2],4).tolist(),np.round(np.ptp(deck[:,2]),5))
        assert np.ptp(deck[:,1])==100. and np.ptp(deck[:,2])==72.
