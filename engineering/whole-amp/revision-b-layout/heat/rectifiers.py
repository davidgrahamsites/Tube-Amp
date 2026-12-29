"""Recover the bridge heat, line current sharing and reservoir ripple on each validated supply deck."""
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
from contextlib import redirect_stdout
import io
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'capture'))
from paths import sha,dump,read,E,R
sys.path.insert(0,str(R/'control'))
import aux_currents as aux

J=aux.j
SP=aux.DEL.spice
BASE=J.trial.SOLVE
DIODE=['D201','D202','D203','D204']


def extract(result):
    t=np.asarray(SP.vector('time'))
    j=int(np.searchsorted(t,5.8))
    assert abs(t[-1]-6)<1.e-8 and t[j]-5.8<.0001
    dt=np.diff(t[j:])
    w=.5*np.r_[dt[0],dt[:-1]+dt[1:],dt[-1]]/dt.sum()
    def mean(x):return float(np.sum(x*w))
    def rms(x):return mean(x*x)**.5
    def v(n):return np.asarray(SP.vector(n))[j:]
    traces={d:v('@'+d.lower()+'[id]') for d in DIODE}
    pairs={'CTRL_AC1':(0,2,-1),'CTRL_AC2':(1,3,-1),'BRIDGE_POS':(0,1,1),'BRIDGE_NEG':(2,3,1)}
    bus={}
    for k,(a,b,s) in pairs.items():
        x,y=[traces[DIODE[i]] for i in (a,b)]
        total=rms(x+s*y)
        cross=mean(x*y)*2*s
        bus[k]=dict(rms_A=total,mean_cross_A2=cross,relative_cross=cross/total**2)
        if a<2 and s<0:
            err=rms(x+s*y+v('i(v'+('a' if a==0 else 'b')+')'))
            assert err<1.e-5,(k,err)
    ripple={}
    z=result['ESR_ohm']
    for ref,src,cap in [('C201','rawp','cp'),('C208','rawn','cn')]:
        i=(v('v('+src+')')-v('v('+cap+')'))/z
        u=abs(mean(v('v('+src+')')))
        ripple[ref]=dict(rms_A=rms(i),esr_W=mean(i*i)*z,leakage_W=u*result['bank_leakage_A'])
    assert abs(max(a['rms_A'] for a in ripple.values())-result['bank_ripple_rms_A'])<1.e-7
    dice={d:dict(**result['diodes'][d],rms_A=rms(x),mean_A=mean(x)) for d,x in traces.items()}
    gap=max(abs(sum(dice[d]['mean_A'] for d in diodes)-result['load_A'][key]-result['bank_leakage_A'])
             for diodes,key in [(DIODE[:2],'IP'),(DIODE[2:],'IN')])
    assert all(z['steady_W']>0 for z in dice.values())
    return dict(diode=dice,reservoir=ripple,bus=bus,capacitance_uF=result['capacitance_uF'],
           esr_ohm=z,model_hash=result['deck_sha256'],samples=len(w),load_A=result['load_A'],
           charge_balance_A=gap,winding_rms_A=result['winding_rms_A'],rms_A=max(bus[b]['rms_A'] for b in ('CTRL_AC1','CTRL_AC2')))


def play(row):
    capture=[]
    def observed(*args,**kwargs):
        r=BASE(*args,**kwargs)
        capture.append(extract(r))
        return r
    with TemporaryDirectory() as folder,redirect_stdout(io.StringIO()),patch.object(J.trial,'SOLVE',observed):
        new=J.fixed(Path(folder),row['index'])
    assert new['digest']==row['digest'] and len(capture)==1 and new['precision_retries']==row['precision_retries']
    result=capture[0]
    assert result['model_hash']==row['digest']
    assert abs(new['rms_A']-row['rms_A'])<.0001
    assert abs(result['rms_A']-row['rms_A'])<.001,(result['rms_A'],row['rms_A'])
    return result


def run(folder,limit=0):
    inputs={p.name:sha(p) for p in aux.INPUTS}
    reference=read(aux.SOURCE)
    assert all(inputs.get(k)==v for k,v in reference['hashes'].items())
    rows=reference['rows']
    header=dict(source_hash=sha(aux.SOURCE),reader_hash=sha(Path(__file__)))
    sequence=list(dict.fromkeys([102,453,0,272]+list(range(len(rows)))))
    unique={}
    folder=folder/'thermal-rectifier'
    folder.mkdir(exist_ok=True)
    manifest=aux.TRIAL.trial_manifest()
    with patch.object(aux.TRIAL,'trial_manifest',lambda:manifest):
        for i in sequence:
            row=rows[i]
            key=row['digest']
            if key in unique:continue
            f=folder/(key[:24]+'.json')
            data=read(f) if f.exists() else {}
            if data.get('inputs')!=header:
                print('rectifiers.py',len(unique)+1,i,row['line_V'],flush=True)
                data=dict(inputs=header,result=play(row))
                dump(f,data)
            item=data['result']
            assert item['model_hash']==key
            unique[key]=item
            if limit and len(unique)>=limit:return
    assert len(rows)==464 and len(unique)==336
    summary=[]
    for r in rows:
        a=unique[r['digest']]
        assert abs(a['winding_rms_A']-r['rms_A'])<.0001
        summary.append(dict(index=r['index'],line_V=r['line_V'],mode=r['delivered_load']['name'],**a))
    out=dict(**header,cases=len(rows),decks=len(unique),hardware_verified=False,release=False,rows=summary,
        worst_die_W={k:max(r['diode'][k]['steady_W'] for r in summary) for k in DIODE},
        worst_rms_A=max(r['rms_A'] for r in summary),
        worst_balance_A=max(r['charge_balance_A'] for r in summary),
        worst_relative_cross=max(abs(b['relative_cross']) for r in summary for b in r['bus'].values()))
    print('diode maxima',out['worst_die_W'],out['worst_rms_A'],out['worst_balance_A'],out['worst_relative_cross'])
    dump(E/'loss-rectifier.json',out)


if __name__=='__main__':run(Path(sys.argv[1]),int(sys.argv[2]) if len(sys.argv)>2 else 0)
