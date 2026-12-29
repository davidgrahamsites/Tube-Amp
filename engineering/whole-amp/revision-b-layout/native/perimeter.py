"""Use the same conservative square corners on all interior layer and rule boundaries."""


def shoulders(shape):
    assert len(shape)>=4 and len(shape)%3==1
    for i in range(2,len(shape)-2,3):
        top=shape[i][1]
        cut=shape[i+2][0]
        assert shape[i+1]==[cut+2,top] and shape[i+2][1]==top+2
        yield cut,top


def inset(shape,d):
    w,h=map(max,zip(*shape))
    assert 0<d<min(w,h)/2
    x=w
    path=[(d,d),(w-d,d)]
    for u,back in shoulders(shape):
        assert d<u<x and d<back<h
        path.extend([(x-d,back-d),(u-d,back-d)])
        x=u
    return path+[(x-d,h-d),(d,h-d)]
