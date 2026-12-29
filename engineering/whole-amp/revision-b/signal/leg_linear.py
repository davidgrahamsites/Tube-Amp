"""Extract differential admittance at the TPA model terminals. Screen resistance changes only."""
import json
import sys
from pathlib import Path
import numpy as np
import bin_snapshot as snap
from bin_snapshot import rm,sha,E,read,digest
from fitted_thermal import tt

BASE=.1595
SP=tt.SP


def terminal(deck,hz,resistance):
    SP.load(deck)
    try:
        SP.cmd('op')
        SP.cmd(f'ac lin 1 {hz} {hz}')
        def node(k):
            v,=SP.vector('v('+k+')')
            assert np.isfinite(v)
            return complex(v)
        a,b,c,d,output=map(node,('srcp','srcn','legp','legn','fx_return'))
        assert abs(a+b)<1.e-9 and abs(c+d)<1.e-7
        y=((a-b)-(c-d))/resistance/(c-d)
        assert y.real>=0 and abs(y)>0
        return dict(hz=hz,leg_ohm=resistance,Y_S=[y.real,y.imag],gain=abs(output),
              bridge_V=abs(a-b),filtered_V=abs(c-d))
    finally:
        SP.cmd('destroy all')
        SP.cmd('remcirc')


def ratio(data,ohm):
    y=complex(*data['Y_S'])
    return abs((1+data['leg_ohm']*y)/(1+ohm*y))


def change(d,r):
    for k in ('Rbridgep','Rbridgen'):
        assert d.count(k+' ')==1
        d=rm.replace(d,k,r)
    return d


def extract(folder,row,direct):
    cold,end,_=snap.deck(folder,row)
    a=terminal(cold,1000,BASE)
    b=terminal(end,20000,BASE)
    dev=abs(a['gain']*.1/np.sqrt(2)-row['calibration']['initial_Vrms'])
    assert dev<1.e-5,dev
    test=[]
    if direct:
        for deck,x,r in [(cold,a,.105),(end,b,.105),(end,b,.225)]:
            ref=terminal(change(deck,r),x['hz'],r)
            calc=x['gain']*ratio(x,r)
            assert abs(calc-ref['gain'])<1.e-4,(calc,ref)
            test.append(dict(comparison=ref,estimated=calc,error=calc-ref['gain']))
    return dict(case=snap.identity(row),key=row['key'],initial=a,final=b,
            reference_peak_V=row['result']['peak_V'],direct=test)


def gather(folder,check=False):
    cache=folder/'t05-ac-resistance'
    cache.mkdir(exist_ok=True)
    inputs={p.name:sha(p)for p in map(Path,[__file__,snap.__file__,tt.__file__,rm.__file__])}
    rows=[]
    for j,src in enumerate(snap.jobs(folder,['screen'])):
        direct=(j in [0,7,12])
        key=digest([inputs,src['key'],direct])
        file=cache/(key[:28]+'.json')
        if not file.exists():
            assert not check,file
            item=extract(folder,src,direct)
            file.write_text(json.dumps(dict(key=key,data=item),allow_nan=False)+'\n')
        rec=read(file)
        assert rec['key']==key and rec['data']['key']==src['key']
        item=rec['data']
        rows.append(item)
        print('leg_linear.py',j+1,item['case'],item['final']['Y_S'],flush=True)
    assert len(rows)==18 and sum(len(x['direct'])for x in rows)==9
    result=dict(inputs=inputs,rows=rows,hardware_verified=False,release=False,
        scope='AC ratios at the existing trip points. The linear model predicts only small changes in the low-level fundamental. It does not establish full signal gain, switching behavior or fit.')
    out=E/'leg-linear.json'
    if check:assert result==read(out)
    else:out.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':gather(Path(sys.argv[1]),'--check'in sys.argv)
