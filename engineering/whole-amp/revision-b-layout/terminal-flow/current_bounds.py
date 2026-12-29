"""Use archived means and RMS currents to bound the same terminal formulas without waveforms."""
from pathlib import Path
import json,sys
import numpy as np
import signed_paths as basis
from signed_paths import sha,read,HERE,HOLD,P,E,replay,cm,NATIVE,TUBE

MATCH=P/'mated-reservoir.json'
OUT=E/'envelope.json'


def limits(k,group,keys,avg,sd):
    A=np.stack([cm.vector(keys,s)for s in cm.SINKS[k].values()])
    R=np.asarray(group['terminal_ohm'])
    assert list(cm.SINKS[k])==group['sinks'] and group['anchor']==cm.ANCHOR[k]
    assert np.linalg.eigvalsh(R).min()>-1.e-12
    # Bound the fluctuating current after taking the signed mean. Sum the
    # coefficients before taking their absolute values at a shared contact.
    mean=A@avg
    delta=abs(A)@sd
    B=A.sum(axis=0)
    source=np.hypot(B@avg,abs(B)@sd)
    power=mean@R@mean
    ac=delta@abs(R)@delta
    volts=np.hypot(R@mean,abs(R@A)@sd)
    assert min(power,ac)>=0.
    return dict(mean_W=float(power),ceiling_W=float(power+ac),ceiling_drop_V=float(volts.max()),
        anchor_mean_A=float(B@avg),anchor_ceiling_A=float(source),
        pin_ceiling_A=dict(zip(group['sinks'],map(float,np.hypot(mean,delta)),strict=True)))


def cards(folder,filename,groups,fixture):
    deck,_,_,last,meta=replay.circuit(folder,filename[5:-5])
    assert meta['fixture']==fixture and meta['file']==filename
    cm.forms(last['cards'],deck,NATIVE.read_text(),TUBE)
    keys=meta['cards']
    a=np.asarray([last['cards'][k]['mean_A']for k in keys])
    s=np.asarray([last['cards'][k]['rms_A']for k in keys])
    assert np.all(np.isfinite(s))and (s>=abs(a)-1.e-12).all()
    # Use the variance of each saved card. Permit only roundoff below zero.
    dev=np.sqrt(np.maximum((s-a)*(s+a),0.))
    rows={k:limits(k,groups[k],keys,a,dev) for k in cm.SINKS}
    return dict(fixture=fixture,source=meta['archive'],line_V=meta['line_V'],
            end_s=meta['end_s'],span_s=meta['span_s'],samples=last['samples'],paths=rows)


def verify(saved,source):
    assert source['source']==saved['archive']and source['fixture']==saved['fixture']
    assert saved['accepted']
    for k,x in saved['paths'].items():
        y=source['paths'][k]
        assert y['mean_W']-1.e-19<=x['foil_W']<=y['ceiling_W']+1.e-19
        assert x['max_rms_drop_V']<=y['ceiling_drop_V']+1.e-12
        assert x['into_board_rms_A']<=y['anchor_ceiling_A']+1.e-12
        for p,q in x['sinks'].items():assert q['rms_A']<=y['pin_ceiling_A'][p]+1.e-12


def build(folder,check):
    groups,_=basis.verify()
    record=read(MATCH)
    assert record['boards']['main']==sha(NATIVE)
    rows={};mapping={}
    for x in record['rows']:
        if x['mode']!='target'or x['mm']!=1.:continue
        f=folder/'board/mated'/x['file']
        assert sha(f)==x['stamp']
        h=read(f)
        filename=h['source']
        assert h['signal']==x['tag'] and h['circuit']==x['circuit']
        fixture=h['circuit']['fixture']
        if filename not in rows:rows[filename]=cards(folder,filename,groups,fixture)
        assert rows[filename]['source']==h['source_hash'] and rows[filename]['fixture']==fixture
        mapping[x['tag']]=filename
    assert len(rows)==19 and len(mapping)==24
    control=E/'waves-220-128.json'
    verify(read(control),rows['loss-waves-220-128.json'])
    extra=E/'drive-132-64.json'
    verify(read(extra),rows['loss-drive-132-64.json'])
    report={}
    for k in cm.SINKS:
        worst=max(rows,key=lambda f:rows[f]['paths'][k]['ceiling_W'])
        high=max(rows,key=lambda f:rows[f]['paths'][k]['ceiling_drop_V'])
        report[k]=dict(source=worst,upper_W=rows[worst]['paths'][k]['ceiling_W'],
           drop_source=high,upper_V=rows[high]['paths'][k]['ceiling_drop_V'])
    inputs={str(p.relative_to(HERE.parent)):sha(p)for p in
            (MATCH,control,extra,Path(__file__),Path(cm.__file__),Path(replay.__file__),Path(basis.__file__))}
    data=dict(inputs=inputs,rows=rows,signals=mapping,largest=report,**HOLD)
    raw=json.dumps(data,allow_nan=False,sort_keys=True,separators=(',',':'))+'\n'
    if not check:OUT.write_text(raw)
    assert OUT.read_text()==raw
    print('current_bounds.py',len(rows),len(mapping),report['B_PRE'])


if __name__=='__main__':
    assert __debug__
    build(Path(sys.argv[1]),'--check'in sys.argv)
