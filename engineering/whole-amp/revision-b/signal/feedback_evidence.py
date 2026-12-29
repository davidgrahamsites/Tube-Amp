import json
import sys
from hashlib import sha256
from pathlib import Path
import direct_feedback as direct

sf=direct.sf
OUT=sf.p.m.OUT
FIELDS=direct.FIELDS


def read(path):
    return json.loads(path.read_text())


def key_check(root,line,tag):
    pt=sf.bank.read(root,line)
    source,copper=sf.p.source(root,pt)
    circuits=sf.p.options(source,copper,True)
    assert len(circuits)==14
    head=Path(sf.__file__).read_bytes()+Path(sf.r.__file__).read_bytes()
    loads,limits=sf.bounds(tag)
    for index,v in enumerate(loads):
        name=root/f'expanded-{tag}-{line}-{index}-{sf.PPD}.json'
        if not name.is_file():
            yield index,False,None
            continue
        rec=read(name)
        assert rec['grid']==sf.PPD and rec['line_V']==float(line) and rec['input']==pt
        assert rec['limits']==[list(x) for x in limits] and rec['base']==v
        decks=[sf.operating(d,v) for w,d,diff in circuits]
        keys=[sf.bank.key(d,sf.PPD) for d in decks]
        valid=sha256(head+json.dumps(keys).encode()).hexdigest()==rec['key']
        yield index,valid,rec


def pending(root):
    tasks={}
    for line in sf.LINES:
        for tag in ('wide','tight','damper'):
            bad=[i for i,valid,r in key_check(root,line,tag) if not valid]
            if bad:tasks[f'{line}-{tag}']=bad
        print('checked',line,tasks,flush=True)
    return tasks


def aggregate(root,tag,line):
    trials=[]
    configs=[]
    for i,valid,r in key_check(root,line,tag):
        assert valid,(line,tag,i,'stale or missing')
        assert r['score']['cases']==20736 and len(r['dc'])==14
        errors=r['score']['cases']-r['score']['passed']
        assert errors>=0 and all(v['dc_delta_V']<1.e-5 for v in r['dc'])
        assert sum(t['score']['cases'] for t in r['groups'])==r['score']['cases']
        assert sum(t['score']['passed'] for t in r['groups'])==r['score']['passed']
        configs.append(dict(index=i,key=r['key'],input=r['base'],score=r['score'],lead=r['groups'],
            hazard=r['danger'],first_failures=r['first_failures'],
            maximum_bias_delta_V=max(t['dc_delta_V'] for t in r['dc']),
            maximum_fit_error=max(t['winding'] for t in r['dc'])))
        trials.append(r)
    winners={}
    for name in FIELDS:
        i,v,q,digest=direct.worst(trials,name)
        winners[name]=dict(index=i,dc_input=v,selection=q,source_key=digest)
    return dict(line=line,rails=trials[0]['input']['rails'],total=sum(t['score']['cases'] for t in trials),
        passed=sum(t['score']['passed'] for t in trials),
        failures={k:sum(t['score']['failures'][k] for t in trials) for k in ('peak_dB','gm_dB','pm_deg')},
        hazard_segments=sum(t['danger'] for t in trials),
        critical=winners,groups=configs)


def build(root,tag):
    rows=[aggregate(root,tag,line) for line in sf.LINES]
    dc,ac=sf.bounds(tag)
    return dict(tag=tag,dc=dc,input_intervals=ac,lines=rows,total=sum(v['total'] for v in rows),
        passed=sum(v['passed'] for v in rows),hazard_segments=sum(v['hazard_segments'] for v in rows))


def recheck(root):
    use=[('damper',line,field) for line in sf.LINES for field in FIELDS[:4]]
    use.extend([('tight','120','peak_dB'),('tight','220','peak_dB'),('wide','108','peak_dB')])
    rows=[]
    for tag,line,field in use:
        part=direct.validate(root,tag,line,field)
        assert max(abs(x) for x in part['differences'].values())<.01
        assert bool(part['dense']['passed'])==(tag=='damper')
        rows.append(part)
    assert len(rows)==31
    return rows


def run(root):
    trials=[build(root,tag) for tag in ('wide','tight','damper')]
    assert all(r['total']==1161216 for r in trials)
    assert all(r['passed']<r['total'] for r in trials[:2])
    assert trials[2]['passed']==trials[2]['total']
    rows=recheck(root)
    presence=read(OUT/'feedback-presence.json')['rows']
    assert len(presence)==28 and sum(t['checks'] for t in presence)==7392
    assert set(t['physical'] for t in presence)==set(t['key'] for t in rows[:28])
    comparison=dict(
        total=sum(t['checks'] for t in presence),passed=sum(g['pass_count'] for t in presence for g in t['limits']),
        extra_stress=sum(g['pass_count'] for t in presence for g in t['limits'] if g['cable_nF']>2.),
        hazard_segments=sum(g['hazard'] for t in presence for g in t['limits']),
        max_anchor_difference=max(abs(a) for t in presence for a in t['anchor_difference'].values()))
    output=dict(hardware_verified=False,release=False,
        method='Seven idle bias points. Use the same 14 accepted windings. Each of 162 tap, load and Presence selections has 8 operating point variants and 128 linear component endpoints. Limits apply to the injected signal and its return ratio. No listening, clipping or real speaker proof.',
        order=['C22_pF','C150_pF','R150_ohm','RV9_scale','R151_ohm','C151_nF','Llead_nH'],
        gain_margin_min_dB=10.,phase_margin_min_deg=45.,peak_limit_dB=3.,normalization_Hz=1000,
        sweep_points_per_decade=sf.PPD,lines=sf.LINES,grids=trials,direct=rows,presence=comparison,
        sources={p.name:sha256(p.read_bytes()).hexdigest() for p in
           [Path(__file__),OUT/'feedback-presence.json',*[Path(mod.__file__) for mod in
           (sf,sf.r,direct,direct.norton,sf.PORT,sf.p,sf.bank,direct.ac)]]})
    (OUT/'feedback-grid.json').write_text(json.dumps(output,indent=1,allow_nan=False)+'\n')
    print([(g['tag'],g['passed'],g['total']) for g in trials],comparison,flush=True)


if __name__=='__main__':run(Path(sys.argv[1]))
