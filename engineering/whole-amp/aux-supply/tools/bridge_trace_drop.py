"""Insert native bridge trace resistance into the CB-134 winding and load cases."""
from concurrent.futures import ProcessPoolExecutor
import hashlib
import re
import json
from unittest.mock import patch
from main_audio_load import RESULTS, rectifier_jobs, compare, summary
from veto_supply_load import replay
import screen_envelope

COPPER=RESULTS.parents[1]/'three-board-layout/review/rectifier-copper.json'

def branch_resistances(network,foil_um):
    # Eliminate only internal series junctions. This preserves the resistance
    # matrix seen at every physical pad and avoids micro-ohm intermediate nodes.
    rho=.01724*(1+.00393*(100-20))
    protected=set(network['pins'].values())
    graph={}
    for seg in network['tracks']:
        a,b=seg['a'],seg['b']
        r=rho*(seg['length_mm']/1000)/(seg['width_mm']*foil_um/1000)
        assert b not in graph.get(a,{}) and a!=b and r>0
        graph.setdefault(a,{})[b]=graph.setdefault(b,{})[a]=r
    for node in list(graph):
        if node in protected or len(graph[node])!=2:
            continue
        a,b=graph[node]
        resistance=graph[a].pop(node)+graph[b].pop(node)
        assert b not in graph[a]
        graph[a][b]=graph[b][a]=resistance
        del graph[node]
    return [(a,b,r) for a,neighbors in graph.items() for b,r in neighbors.items() if a<b]

def equivalent_arms(network,foil_um=35):
    # Each AC island has three terminals. The common arm carries the winding
    # current. The other two arms each carry a single diode current.
    pins=network['pins']
    adjacency={}
    for a,b,r in branch_resistances(network,foil_um):
        adjacency.setdefault(a,[]).append((b,r))
        adjacency.setdefault(b,[]).append((a,r))
    def resistance(ref1,ref2):
        def visit(node,previous):
            if node==pins[ref2]:
                return 0.
            for neighbor,r in adjacency[node]:
                if neighbor!=previous:
                    rest=visit(neighbor,node)
                    if rest is not None:
                        return r+rest
        return visit(pins[ref1],None)
    arm={}
    diode={}
    for winding,entry,a,k in [('RA','JC008.1','D201.3','D203.2'),('RB','JC009.1','D202.3','D204.2')]:
        r1,r2,r12=resistance(entry,a),resistance(entry,k),resistance(a,k)
        common=(r1+r2-r12)/2
        assert min(common,r1-common,r2-common)>-1e-10
        arm[winding]=max(0,common)
        diode[a[:4]]=max(0,r1-common)
        diode[k[:4]]=max(0,r2-common)
    diode['D202']+=resistance('D201.2','D202.2')
    diode['D204']+=resistance('D203.3','D204.3')
    # The uniform-width CB-137 source also has six independent centre-line lengths.
    widths={s['width_mm'] for s in network['tracks']}
    if len(widths)==1:
        per_mm=.01724*(1+.00393*80)/(widths.pop()*foil_um)
        for path,length in network['paths_mm'].items():
            start,end=path.split(' to ')
            assert abs(resistance(start,end)-length*per_mm)<1e-6,path
    return arm,diode

def insert(deck,network,lead_ohm,foil_um=35,centre_tap_ohm=0,ac_lead_ohm=0,*,arms_override=None,negative_lead_ohm=None):
    arm,diode=equivalent_arms(network,foil_um) if arms_override is None else arms_override
    negative_lead = lead_ohm if negative_lead_ohm is None else negative_lead_ohm
    assert bool(lead_ohm)==bool(negative_lead)
    lines=[]
    for line in deck.splitlines():
        words=line.split()
        if centre_tap_ohm and words and words[0] in ('VA','VB'):
            assert words[2]=='0'
            words[2]='transformer_ct'
            line=' '.join(words)
        if line=='.end' and centre_tap_ohm:
            lines.append(f'Rcentre transformer_ct 0 {centre_tap_ohm}')
        if words and words[0] in arm:
            line=' '.join(words[:3]+[f'{float(words[3])+arm[words[0]]+ac_lead_ohm:.12g}'])
        elif words and words[0] in diode:
            name,a,k,_=words
            if lead_ohm:
                a='bridge_n' if a=='rawn' else a
                k='bridge_p' if k=='rawp' else k
            line=f'{name} {a} {k} rect_{name}'
        elif line.startswith('.model rect D('):
            rs=re.search(r'Rs=([^ )]+)',line)
            assert rs
            for name,r in diode.items():
                spec=line.replace('model rect ','model rect_'+name+' ')
                lines.append(spec.replace(rs[0],f'Rs={float(rs[1])+r:.12g}'))
            if lead_ohm:
                lines.extend((f'RleadP bridge_p rawp {lead_ohm}',f'RleadN bridge_n rawn {negative_lead}'))
            continue
        lines.append(line)
    return '\n'.join(lines)+'\n'

def simulate(args):
    job,lead=args
    return simulate_feed(job,COPPER,35,lead,0)

def simulate_feed(job,copper_file,foil_um,lead_ohm,centre_tap_ohm,ac_lead_ohm=0):
    original=screen_envelope.spice.load
    network=json.loads(copper_file.read_text())
    used=[]
    def load(deck):
        final=insert(deck,network,lead_ohm,foil_um,centre_tap_ohm,ac_lead_ohm)
        used.append(hashlib.sha256(final.encode()).hexdigest())
        return original(final)
    with patch.object(screen_envelope.spice,'load',load):
        row=compare(replay(job))
    assert len(used)==1
    row['deck']=used[0]
    return row

def main():
    jobs=rectifier_jobs()
    results={}
    with ProcessPoolExecutor(max_workers=3) as workers:
        for lead in (0.,.025):
            cases=list(workers.map(simulate,[(j,lead) for j in jobs]))
            assert len(cases)==36
            results[str(lead)]=dict(positive_raw_min_V=min(c['positive_V']['min'] for c in cases),
                  negative_raw_min_V=min(c['negative_V']['min'] for c in cases),
                  candidate_feed=summary(cases,'separate_U5_trial'),cases=[dict(
                      deck=c['deck'],mains_V=c['mains_V'],curve=c['curve'],load=c['load'],
                      positive_raw_min_V=c['positive_V']['min'],negative_raw_min_V=c['negative_V']['min'],
                      U4_input_min_V=min(r['separate_U5_trial']['U4_input_min_V'] for r in c['rows'])) for c in cases])
    base=json.loads((RESULTS/'main-audio-load.json').read_text())
    assert results['0.025']['positive_raw_min_V']<results['0.0']['positive_raw_min_V']<base['positive_raw_min_V']
    assert results['0.025']['negative_raw_min_V']<results['0.0']['negative_raw_min_V']<base['negative_raw_min_magnitude_V']
    report=dict(checkpoint='CB-137',copper_sha256=hashlib.sha256(COPPER.read_bytes()).hexdigest(),
                equivalent_copper_ohm=equivalent_arms(json.loads(COPPER.read_text())),
                temperature_C=100,foil_um=35,bank_nodes=['D201.2','D203.3'],extra_each_rail_ohm=[0,.025],
                baseline={'positive_raw_min_V':base['positive_raw_min_V'],'negative_raw_min_V':base['negative_raw_min_magnitude_V'],
                          'U4_input_min_V':base['separate_U5_trial']['U4_input_min_V']},scenarios=results,
                limits='Rail-voltage evidence only. Upstream diode-terminal loss estimates are excluded because they contain copper drop. Nominal etched width, no temperature gradients, no pad resistance, common return impedance, mutual or lead inductance. Rectifier charge peaks, supply ripple and bank fit require prototype evidence.')
    (RESULTS/'bridge-trace-drop.json').write_text(json.dumps(report,indent=2)+'\n')
    for lead,r in results.items():print(lead,r['positive_raw_min_V'],r['negative_raw_min_V'],r['candidate_feed']['U4_input_min_V'])

if __name__=='__main__':
    main()
