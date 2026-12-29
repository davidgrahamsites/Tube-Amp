"""Check field identity, local heat inputs and heat flow before exporting any installed case."""
from display_set import *
from thermal_fields import collect
import numpy as np
import plug_cases as control


def devices(signal):
    rows={k:{t:d[t]for t in ('W','A','type','note')}for k,d in signal.lands.items()}
    assert len(rows)==430
    for a,b in [('R21','R146'),('R22','R145')]:
        old=rows[a]
        for k in (a,b):
            rows[k]=dict(old,A=.5*old['A'],W=.5*old['W'],note='Half of the modeled branch current and loss in each equal 200 kΩ body.')
    branch=engine.ref.bank.apportioned(signal)
    for k,w in branch['power_by_part_W'].items():
        rows[k]=dict(W=w,A=branch['primary_A'if k=='R17'else'secondary_A'],type='trial',
            note='One of four physical feed resistors. Maintain the 10 kΩ equivalent.')
    assert len(rows)==435
    return rows


def layout(files,geo):
    b={}
    for k,p in files.items():
        d=read(geo[k])
        assert d['pcb_hash']==sha(p)
        parts={r:dict(box=v['box'],pins=[pad[2:4]for pad in v['pads']if pad[0]],sheet=' '.join(v['sheet'].split()))
            for r,v in d['parts'].items()if any(pd[0]for pd in v['pads'])}
        b[k]=dict(parts=parts,layers=d['layers'],name=NAMES[k],hash=d['pcb_hash'])
    assert sum(len(d['parts'])for d in b.values())==435
    return b


def pair(work,case,model,key,prior,devices,ids):
    mode,h,tag,state=case
    doc,source=engine.solve(work,mode,h,tag,state,key,layout=model)
    base,_=control.solve(work,mode,h,tag,state,prior)
    file,grid=engine.path_for(work,mode,h,tag,state,model)
    before=control.path_for(work,mode,h,tag,state)[0]
    assert all(doc[q]==base[q]for q in ('circuit','bridge_input','pose','basis','mode','step_mm','state','signal'))
    assert doc['boards']==ids and base['boards']['reverb']==ids['reverb']
    d=doc['result'];v=base['result']
    assert d['condition']==v['condition'] and d['condition']['air']==70.
    assert d['lead_case']==v['lead_case'] and len(d['land_C'])==435 and len(d['devices'])==14
    assert set(devices)==set(d['land_C'])==set(v['land_C'])
    assert d['bank']==v['bank']
    assert abs(sum(t['W'] or 0. for t in devices.values())-d['watts']['device'])<1.e-9
    assert abs(sum(d['local_W'].values())-d['watts']['copper_local'])<1.e-8
    for k,t in d['devices'].items():
        if k!='C141':assert abs(t['power_W']-devices[k]['W'])<1.e-10,k
    data=dict(file=file.name,digest=sha(file),fields_hash=doc['fields_hash'],prior=sha(before),circuit=doc['circuit'],
        mode=mode,h=h,tag=tag,state=state,condition=d['condition'],lead=d['lead_case'],watts=d['watts'],local=d['local_W'],
        board=d['board'],plate=d['capacitor'],bodies=d['devices'],balance=d['balance'],error=d['conservation_error_W'],
        residual=d['max_residual_W'],delta={b:g['peak_C']-v['board'][b]['peak_C']for b,g in d['board'].items()},
        links=d['links'],land=d['land_C'],before={k:q['peak_C']for k,q in v['land_C'].items()})
    if h==.5 and state=='nominal':
        data.update(fields=collect(grid,doc),flow=d['heat_flow'])
    return data


def export(work,label,sample):
    model,files,geo=select(label)
    ids=model.identities()
    stamp=engine.stamp(model)
    prior=control.stamp()
    b=layout(files,geo)
    keys=set().union(*(d['parts']for d in b.values()))
    loads=E/(label+'-loads.json')
    current=read(loads)
    assert current['boards']==ids and current['source']==model.stamp()
    inputs={}
    entries=[]
    for spec in engine.ref.MODES:
        mode,h=spec.split(':')
        for tag,state in engine.prior.jobs(mode,float(h)):
            if sample and (mode!='target'or tag!='102-drive-64'or state!='nominal'):continue
            if tag not in inputs:
                s,evt,src=engine.ref.heat.inputs(work,tag)
                assert evt is None and current['inputs'][tag]==sha(src[0])
                inputs[tag]=devices(s)
                assert set(inputs[tag])==keys
            rec=pair(work,(mode,float(h),tag,state),model,stamp,prior,inputs[tag],ids)
            assert abs(rec['watts']['copper_80']-sum(current['totals'][tag]['copper_W80'].values()))<1.e-9
            entries.append(rec)
    assert stamp==engine.stamp(model)and prior==control.stamp()
    if not sample:
        assert len(entries)==107 and len(inputs)==24
        assert sum('fields'in q for q in entries)==48
    output=dict(boards=b,inputs=inputs,order=list(TAGS),set=label,entries=entries,
        code={n:sha(HERE/n)for n in ('thermal_export.py','display_set.py','thermal_fields.py')},
        copper=sha(loads),prior=prior,stamp=stamp,**HOLD)
    return output


if __name__=='__main__':
    assert __debug__
    name=sys.argv[2]
    test='--sample'in sys.argv
    obj=export(Path(sys.argv[1])/'board',name,test)
    namefile=E/(name+'-heat.js')if not test else Path(sys.argv[1])/'board'/name/'sample.js'
    save(namefile,obj,'--check'in sys.argv,name+'Heat')
    print('thermal_export.py',name,len(obj['entries']),namefile.stat().st_size,flush=True)
