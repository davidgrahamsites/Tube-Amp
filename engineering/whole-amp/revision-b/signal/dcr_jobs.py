"""Repeat the earlier Mable stress sweep on one architecture. Keep each netlist hash separate."""
from pathlib import Path
from time import process_time
from platform import machine
from unittest.mock import patch
import json
import sys
import mable_dcr as m

ORIGINAL=m.fixture
FIT=m.rm.make
FIRST=m.high_wire


def identity(q):
    return q['pF'],q['initial_ohm'],q['warm_K'],int(q['side']=='high'),q['hz'],q['n']


def compare(old,new):
    assert identity(old)==identity(new)
    new=json.loads(json.dumps(new,allow_nan=False))
    # Keep the chosen signs and physical component values bit-identical. The linear score is a derived float.
    for k in ('initial_signs','drift_signs','before','after'):assert old['corner'][k]==new['corner'][k],k
    assert abs(old['corner']['proxy']-new['corner']['proxy'])<1.e-13
    for k in ('bridge_dB','LC','leak_H','capacitors_pF','limits_V'):assert old[k]==new[k],k
    delta={}
    for k,u in [('margin_V',.0005),('winding_W',.00001),('trim_ohm',.00001),('peak_V',.0005)]:
        delta[k]=abs(old[k]-new[k])
        assert delta[k]<u,(k,old[k],new[k])
    assert (old['margin_V']<0)==(new['margin_V']<0)
    return dict(case=identity(old),left=old['key'],right=new['key'],delta=delta)



def loose_first(base):
    # The installed simulator retains the return fixture's cshunt. Finish every
    # loose circuit before the first return calibration. Never relax the AC comparison.
    ac=m.ac
    table={}
    comparisons=[]
    for pf,parts in m.POPS.items():
        info,_,_=ORIGINAL(base,pf,parts)
        ll=info['scenario']['adjust']['Lleak']
        for value in m.OHMS.values():
            with patch.object(ac.loose,'RHI',value):
                pair=[]
                for both in (False,True):
                    net=ac.circuit(ll,pf,both)
                    assert net not in table
                    v=ac.solve(net)
                    assert not any('cshunt' in s.lower() for s in ac.sp.logs)
                    table[net]=v
                    pair.append(v)
                for hz in ac.FREQ:
                    expected=ac.by_hand(hz,ll,pf)[3]
                    gain=pair[1][hz][1]/pair[0][hz][0]
                    delta=abs(expected-gain)
                    assert delta<1.e-8,(pf,value,hz,delta)
                    comparisons.append(dict(pF=pf,ohm=value,hz=hz,error=float(delta)))
    assert len(table)==12 and len(comparisons)==18
    print('dcr_jobs.py loose AC before return',len(comparisons),max(a['error'] for a in comparisons),flush=True)
    return table,comparisons


def run(base):
    now=process_time()
    saved={}
    stage=base/'validated-replays'
    stage.mkdir(exist_ok=True)
    old={identity(r):r for p in base.glob('mable-dcr-*.json') for r in [m.read(p)]}
    manifest=dict(machine=machine(),reader=m.sha(Path(m.__file__)),comparisons=[])
    manifest_path=stage/'origins.json'
    def fixture(_,pf,parts):
        return ORIGINAL(base,pf,parts)
    def repeat(deck,parts,bridge,variant):
        key=(deck,tuple(parts),bridge,tuple(variant.items()))
        if key not in saved:saved[key]=FIT(deck,parts,bridge,variant)
        return saved[key]
    def record(*args):
        row=FIRST(*args)
        if identity(row) in old:
            result=compare(old[identity(row)],row)
            manifest['comparisons'].append(result)
            manifest_path.write_text(json.dumps(manifest,indent=1)+'\n')
            print('dcr_jobs.py',result['case'],result['delta'],process_time()-now,flush=True)
        return row
    if '--compare' in sys.argv:
        for p in stage.glob('mable-dcr-*.json'):
            row=m.read(p)
            if identity(row) in old:print(compare(old[identity(row)],row),flush=True)
        return
    first,summary=loose_first(base)
    manifest['loose_first']=summary
    manifest['runner']=m.sha(Path(__file__))
    used=set()
    def solved(deck):
        used.add(deck)
        return first[deck]
    if '--ac-only' in sys.argv:return
    with patch.object(m.ac,'solve',solved),patch.object(m,'fixture',fixture),patch.object(m.rm,'make',repeat),patch.object(m,'high_wire',record):
        m.run(stage)
    assert set(first)==used
    assert len(manifest['comparisons'])==len(old)
    print('dcr_jobs.py',machine(),len(saved),'calibrations',process_time()-now,flush=True)


if __name__=='__main__':run(Path(sys.argv[1]))
