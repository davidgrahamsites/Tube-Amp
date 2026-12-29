"""Recover the differential load and test independent filter legs against ngspice."""
from pathlib import Path
import sys
import json
import numpy as np
import pair_ac as circuit

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'signal'))
import leg_review as trial
from leg_review import v,rm,sha,read,E

SP=v.b.SP
OUT=E/'pair-ac.json'
SAMPLE=E/'leg-linear.json'
BANDS=E/'leg-bands.json'
OLD={x['key']:x for x in read(BANDS)['rows']}


def measure(deck,hz):
    SP.load(deck)
    try:
        SP.cmd('op')
        SP.cmd(f'ac lin 1 {hz} {hz}')
        def node(key):
            a,=SP.vector(f'v({key})')
            assert np.isfinite(a)
            return complex(a)
        p,n,fp,fn,output=map(node,['srcp','srcn','fp','fn','fx_return'])
        u=p-n
        assert abs(p+n)<1.e-9 and abs(u)>1.e-5
        return (fp-fn)/u,.5*(fp+fn)/u,output/u
    finally:
        SP.cmd('destroy all')
        SP.cmd('remcirc')


def modify(deck,values):
    for key,x in zip(('Lfilterp','Lfiltern','Cfilterp','Cfiltern'),values,strict=True):
        deck=rm.replace(deck,key,x*(1.e-6 if key[0]=='L'else 1.e-9))
    return deck


def terms(original,q,when):
    row=original[when]
    hz=1000 if when=='initial'else 20000
    assert hz==row['hz'] and row['leg_ohm']==v.b.a.BASE
    front=OLD[original['key']]
    assert front['case']==original['case']
    y=circuit.load(hz,complex(*row['Y_S']),*front['original'])
    r=q['room_switch_ohm']+q['cal_choke_ohm']if when=='initial'else q['switch_ohm']+q['choke_ohm']
    return dict(Y_S=[y.real,y.imag],R_ohm=r,hz=hz)


def direct(info,q,deck):
    y=complex(*info['Y_S'])
    f=info['hz']
    nominal=circuit.selected(q['L_uH'],q['C_nF'])
    tests=[nominal]
    for spread in [circuit.TIGHT,circuit.PARTS]:
        a,b=circuit.make(spread)[[5,6]]
        tests.extend([tuple(a),tuple(b)])
    checks=[]
    for j,x in enumerate(tests):
        changed=modify(deck,x)if j else deck
        d,c,out=measure(changed,f)
        est,cm=circuit.forward(f,y,info['R_ohm'],*x)
        if j==0:gain=out/d
        err=max(abs(est-d),abs(c-cm),abs(est*gain/out-1))
        assert err<1.e-6,(f,j,d,c,est,cm,err)
        checks.append(dict(settings=list(x),deck=rm.fixture_hash(changed),diff_abs=abs(d),common_abs=abs(c),
                         transfer_per_V=abs(out),error=float(err)))
    return checks


def gather(folder,pilot=False):
    data=read(trial.FULL)
    linear=read(SAMPLE)['rows']
    results=[]
    assert data['generator']==v.inputs()
    assert not data['release'] and not read(SAMPLE)['release']
    assert len(linear)==18
    for i,prior in enumerate(linear):
        case=data['cases'][i]
        q=case['request']
        assert (q['hz'],q['steps'])==(20000,2400)
        assert v.identity(dict(q,steps=1200))==prior['case']
        row=dict(case=case['case'],margin_V=case['margin_V'],limits_V=case['limits_V'],
                 baseline_Vpk=case['level']['fundamental_Vpk'],request=q,
                 initial=terms(prior,q,'initial'),final=terms(prior,q,'final'))
        row['prior_LC']=OLD[prior['key']]['original']
        cold,hot,_,match=v.build(folder,q)
        assert match==case['fit']
        checks=[]
        for state,deck in [('initial',cold),('final',hot)]:
            z=direct(row[state],q,deck)
            checks.extend(z)
            row[state]['checks']=z
        results.append(row)
        print('pair_direct.py',i+1,case['case'],max(x['error']for x in checks),flush=True)
        if pilot:return
    assert len(results)==18
    return results


def run(folder,verify,pilot):
    sources=[trial.FULL,SAMPLE,BANDS,Path(__file__),Path(circuit.__file__),Path(v.__file__),Path(v.b.__file__)]
    inputs={path.name:sha(path)for path in sources}
    rows=gather(folder,pilot)
    if pilot:return
    assert inputs=={path.name:sha(path)for path in sources}
    data=dict(sources=inputs,cases=rows,hardware_verified=False,release=False,order=0,
             method='Use the old matched-leg AC solution to remove the LC elements and recover the differential load. Check the replacement 6.5 uH circuit directly with equal and opposed legs at 1 and 20 kHz. Keep the original fixed gain. The AC linearization and averaged bridge do not model clipping or switching.')
    if verify:assert read(OUT)==data
    else:OUT.write_text(json.dumps(data,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]),'--check'in sys.argv,'--pilot'in sys.argv)
