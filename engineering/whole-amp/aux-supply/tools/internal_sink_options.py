"""Recompute installed thermal targets from the sampled CB-134 power dissipation."""
import json
import hashlib
from split_regulator_sinks import MODULE, evaluate

def run():
    source=MODULE/'results/main-audio-load.json'
    load=json.loads(source.read_text())
    rows=[r for case in load['cases'] for r in case['rows']]
    scenarios={}
    for name,main,shared in [('present_sinks_7p2',2.25,4.15),('improved_two_body',2.10,3.10)]:
        temperatures=[]
        for row in rows:
            w=row['present']['watts'].copy()
            w['U4']+=.2*(1-row['tolerance'])*row['U4_input_A']**2
            t=evaluate(w,70,main,shared,1,.5)
            for ref in ('U4','U7'):
                t[ref]-=.25*w[ref]
            temperatures.append(t)
        scenarios[name]=dict(U4_sink_K_W=main,shared_sink_K_W=shared,transfer_K_W=.5,
                             maxima_C={ref:max(t[ref] for t in temperatures) for ref in w})
    sensitivity=[]
    for row in rows:
        c=row['separate_U5_trial']['junction_C'].copy()
        w=row['present']['watts']
        c['U4']+=.4*w['U5']
        c['U5']+=.4*(w['U4']+.2*(1-row['tolerance'])*row['U4_input_A']**2)
        sensitivity.append(c)
    report=dict(checkpoint='CB-135',input_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                tolerance_rows=len(rows),two_body=scenarios,
                separate_U5_transfer_0p5_max_C={k:max(t[k] for t in sensitivity) for k in c},
                required_parallel_path_K_W={k:1/(1/target-1/start) for k,target,start in
                                             [('U4',2.10,2.25),('shared',3.10,4.15)]},
                assumptions='7.2 ohm feed, 70 C inlet. Parallel path is a first-order target to the same reference air. Finite chassis conductance and cross heating require a coupled installed test.')
    assert len(rows)==72 and report['separate_U5_transfer_0p5_max_C']['U4']>97
    assert max(scenarios['improved_two_body']['maxima_C'].values())<97
    (MODULE/'results/internal-sink-options.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

if __name__=='__main__':
    print(json.dumps(run(),indent=2))
