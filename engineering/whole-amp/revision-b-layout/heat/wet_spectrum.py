"""Rejoin the 1 µF input capacitor and loaded output to the transient transfer matrix."""
from pathlib import Path
import sys,json
import numpy as np
from scipy.signal import ZoomFFT

E=Path(__file__).resolve().parents[1]/'evidence'
FREQ=np.arange(20.,20001.,20.)
NAMES=['out','io','bo','be']
Y=2j*np.pi*FREQ*1.e-6
EXTRA=1/10000.1-1/110000


def spectra(folder,arch,level,mode,closed,port,cut=1.):
    path=folder/f'wet-pulse-{arch}-{level:g}-{mode}-{int(closed)}-{port}.npz'
    with np.load(path)as f:
        assert (str(f['arch']),float(f['dc']),bool(f['closed']),str(f['port']))==(arch,level,closed,port)
        dt=float(f['dt'])
        w=f['response']
        source=f['source']
        stamp=json.loads(str(f['inputs']))
        dc=f['bias']
        decks=f['decks'].tolist()
    n=int(cut*len(source))
    fft=ZoomFFT(n,[20.,20000.],m=len(FREQ),fs=1/dt,endpoint=True)
    u=fft(source[:n])
    assert min(abs(u))*dt>1.e-5
    result=fft(w[:5,:n])/u[None,:]
    assert np.isfinite(result).all()
    # Return current taken by the input network. SPICE references current into the voltage source.
    result[4]*=-1
    return result,dict(file=path.name,input_sha256=stamp,decks=decks,dt=dt,bias=dc.tolist(),
                    tail=[float(max(abs(k[n-int(.0001/dt):n]))) for k in w])


def restore(a,c):
    # Y is the input capacitor admittance. With other stimuli active the input clamp draws i_e.
    # i = A_i * v + i_e = Y * (v_src - v). Solve this first, then restore all output columns.
    denom=Y+a[4]
    assert min(abs(denom))>1.e-5
    if c is None:
        return a[:4]*(Y/denom)[None,:]
    return c[:4]-a[:4]*(c[4]/denom)[None,:]


def pair(folder,arch,level,mode,cut=1.):
    mat={}
    info=[]
    for closed in (False,True):
        for p in ('source','command','test'):
            if closed and p=='test':continue
            v,n=spectra(folder,arch,level,mode,closed,p,cut)
            info.append(n)
            if p=='source':
                x=v
                mat[p,closed]=restore(x,None)
            else:mat[p,closed]=restore(x,v)
    return mat,info


def load_error(mat,mode):
    z=mat['test',False]
    y=mat[mode,False]
    v=mat[mode,True]
    joined=y-z*(y[0]*EXTRA/(1+z[0]*EXTRA))[None,:]
    return abs(joined-v)*(1. if mode=='source'else .01)


def check(folder,arch,level,mode):
    mat,info=pair(folder,arch,level,mode)
    alt,_=pair(folder,arch,level,mode,.6)
    saved=json.loads((E/'wet-settled.json').read_text())
    for name in ('source','command'):
        err=load_error(mat,name)
        scale=1 if name=='source' else .01
        tail=max(np.max(abs(mat[name,k]-alt[name,k]))*scale for k in [True,False])
        gap=[]
        for q in saved['small_signal']:
            if q['arch']!=arch or q['study']!='fine' or q['command_V']!=level or q['mode']!=name:continue
            for k,short in [('open',False),('shunted',True)]:
                for i,n in enumerate(NAMES):
                    want=complex(*q[k][n])
                    gap.append(scale*abs(want-mat[name,short][i,q['f_Hz']//20-1]))
        print('wet_spectrum.py',level,name,'gain',abs(mat[name,False][0,49]),
            'tail',tail,'anchor',max(gap or [0]),'join',np.max(err),flush=True)


if __name__=='__main__':
    check(Path(sys.argv[1]),sys.argv[2],float(sys.argv[3]),sys.argv[4])
