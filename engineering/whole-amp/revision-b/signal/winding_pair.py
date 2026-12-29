"""Test two winding-specific populations without re-trimming after warm drift."""
import argparse
import json
from pathlib import Path
from hashlib import sha256
from loose_match import E, ft, rm, center

# pF. Use parallel pairs on the external passive return assembly.
POPULATIONS={500:((1500,56),(820,27)),1000:((1600,39),(820,56))}


def setup(folder,extra,pair):
    source=json.loads((E/'loose-match.json').read_text())
    row,=[q for q in source['rows'] if q['high_pF']==extra]
    assert not source['release'] and row['cases'][3]['result']['signed_margin_V']<0
    data,base=ft.fixture(folder,{500:32,1000:33}[extra])
    assert data['scenario']['high_pF']==extra
    data['scenario']['adjust']={'Lleak':row['leak_H']}
    assert base.splitlines().count(f'Cport port 0 {extra}p')==1
    sel=list(rm.VALUES)
    sel[5:7]=[sum(parts)*1e-12 for parts in pair]
    return data,center.bridge(base,20,1e10),sel


def run(folder,extra,edge,pair):
    data,base,sel=setup(folder,extra,pair)
    results=[]
    for hz in (20000,1000,20):
        screen=ft.endpoints(sel,hz,ft.PLANS['tight'][0])
        trial=screen['extremes'][edge]
        for step in ([1200,2400] if hz==20000 else [1200]):
            row=ft.test(folder,data,base,hz,'tight',edge,trial,ft.BRIDGE_STEP,step)
            r=row['result']
            lo,hi=r['window_Vpk']
            peak=r['JR1']['fundamental_Vpk']
            assert abs(min(peak-lo,hi-peak)-r['signed_margin_V'])<1e-8
            assert r['steps']==step and row['inputs']['Lleak']==data['scenario']['adjust']['Lleak']
            row['analytical_combinations']=screen['count']
            results.append(row)
            print('winding_pair.py',extra,edge,pair,hz,step,peak,r['signed_margin_V'],flush=True)
            target=folder/f'pair-{extra}-{sum(pair[0])}-{sum(pair[1])}-{edge}.json'
            target.write_text(json.dumps(dict(pF=pair,extra_pF=extra,edge=edge,rows=results,
                hardware_verified=False,automatic_selection=False,release=False,
                sha256=sha256(Path(__file__).read_bytes()).hexdigest()),indent=1,allow_nan=False)+'\n')
    return results


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('scratch',type=Path)
    p.add_argument('extra',type=int,choices=POPULATIONS)
    p.add_argument('edge',type=int,choices=(0,1))
    a=p.parse_args()
    run(a.scratch,a.extra,a.edge,POPULATIONS[a.extra])
