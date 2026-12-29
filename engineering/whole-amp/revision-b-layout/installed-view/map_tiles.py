"""Preserve the signed terminal matrices when mapping copper loss onto adjacent foil layers."""
from base64 import b64encode,b64decode
import numpy as np
import zlib


def collect(a):
    # A plated segment feeds each adjacent layer with half its loss.
    hole=a[:,0]>0
    z,x,y=a[:,1:4].T.copy()
    x[hole]=np.floor(x[hole]*2)
    y[hole]=np.floor(y[hole]*2)
    assert np.array_equal(x,x.astype(int)) and np.array_equal(y,y.astype(int))
    assert np.all((x>=0)&(x<1024)&(y>=0)&(y<256)&(z>=0)&(z<8))
    slot=((z*256+y)*1024+x).astype(int)
    idx,rows=np.unique(np.r_[slot,slot[hole]+256*1024],return_inverse=True)
    w=a[:,4:].copy()
    w[hole]*=.5
    full=np.vstack((w,w[hole]))
    r=np.array([np.bincount(rows.ravel(),weights=v,minlength=len(idx))for v in full.T])
    assert np.max(abs(r.sum(axis=1)-a[:,4:].sum(axis=0)))<1.e-9
    return idx,r


def encode(a,coeff,totals,layers):
    index,data=collect(a)
    assert max(index)<layers*262144
    assert coeff.shape==(data.shape[0],len(totals))
    # Column-major coefficients are stored as consecutive little-endian arrays.
    packet=index.astype('<u4').tobytes()+data.astype('<f4').tobytes()
    raw=b64encode(zlib.compress(packet,6)).decode()
    q=zlib.decompress(b64decode(raw))
    n=len(index)
    assert np.array_equal(np.frombuffer(q,'<u4',count=n),index)
    small=np.frombuffer(q,'<f4',offset=4*n).reshape(data.shape).astype(float)
    # Check every load, including the bridge covariance term and zero-current states.
    value=small.T@coeff
    assert np.isfinite(value).all() and value.min()>-1.e-10
    clipped=np.maximum(0,value)
    err=np.abs(clipped.sum(axis=0)-totals)
    assert np.all(err<2.e-6*np.abs(totals)+1.e-12),(err,totals)
    watts=np.array([np.bincount(index//262144,weights=v,minlength=layers)for v in clipped.T])
    return dict(n=n,cols=len(data),raw=raw,error_W=float(err.max())),watts
