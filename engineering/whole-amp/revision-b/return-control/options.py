"""Frozen comparisons are read only. Generate the fault options in their own files."""
from hashlib import sha256
import csv,json,sys
from records import E,save
from package_space import boxes,fit,reference
from fault_hold import result,OPTIONS
from fault_budget import population,loads
from steady import states,resistor_fault_mW

LOCK={'feed-control.csv':'74a9bcdd695b5dccb650c814935f15b8f8c30e27b38a947474f44ec3b3aa185c',
       'results.json':'63f7050d14838dfe41072bc0ebfcf0656393b142741fc719e3926d6917d64d9f'}

def inputs():
    for k,v in LOCK.items():assert sha256((E/k).read_bytes()).hexdigest()==v
    with (E/'parts.csv').open()as f:parts=list(csv.DictReader(f))
    for p in parts:p['count']=int(p['count'])
    with (E/'feed-control.csv').open()as f:feed=list(csv.DictReader(f))
    return parts,feed,json.loads((E/'results.json').read_bytes())

def run():
    parts,feed,base=inputs()
    lib=boxes()
    out={}
    comparison=dict(hold=True,hardware_verified=False,operation_authorized=False,order=False,
        OUT_short_267_mW=resistor_fault_mW(),baseline_sha256=LOCK,library=lib,board=reference(),reference=fit(parts,lib),**result())
    for name in OPTIONS:
        pack,inv=population(name,parts,lib)
        rows,cost=loads(name,feed,base['load'])
        out['parts-'+name+'.csv']=pack
        out['feed-'+name+'.csv']=rows
        comparison['variants'][name].update(inventory=inv,power=cost,steady=states(cost['cases'],base['new']['led_A']))
    out['fault.json']=comparison
    return out

if __name__=='__main__':
    if sys.argv[1:]not in (['--write'],['--check']):raise SystemExit('Supply --write or --check')
    data=run()
    assert not set(data)&LOCK.keys()
    save(data,sys.argv[1]=='--check')
    for k,x in data['fault.json']['variants'].items():
        print(k,x['power']['cases'][2],x['inventory'],{i:j for i,j in x['power'].items()if i not in ('cases','extra_uA')})
