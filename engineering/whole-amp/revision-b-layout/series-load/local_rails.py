"""Apply direct SPICE loads to the local installed copper. Keep the separate raw input limits."""
from installed_regulators import *
import numpy as np,ast
import installed_regulators as installed
PATHS=E/'local-paths.json'
RAW=L/'installed-heat/evidence/power-paths.npz'
CASES=E/'boundary.json'
OUTPUT=E/'local-rails.json'
DETAIL=E/'local-39.json'
H=L/'heat'


def probes():
    src=ast.parse((H/'positions.py').read_text())
    ledger,=[n for n in src.body if isinstance(n,ast.ClassDef) and n.name=='Ledger']
    common,=[n.value.value for n in ledger.body if isinstance(n,ast.AnnAssign) and n.target.id=='jack_R']
    trial,=[n.value.value for n in ast.walk(ast.parse((H/'runs.py').read_text()))if isinstance(n,ast.keyword)and n.arg=='jack_R'and n.value.value>0]
    assert (common,trial)==(.01,.05)
    assert "u['U6']+u['U7']"in (H/'contacts.py').read_text()
    assert "load['U6']+iq['U6']-35.e-6,35.e-6"in (H/'assign.py').read_text()
    return common,trial


def calculate(c,profile,d,foil,rules,joints):
    assert profile['digest']==c['reference_digest'] and profile['index']==c['index']
    load=profile['out_A']
    pin=profile['ground_A']
    i4=load['U4']+pin['U4']
    i6=c['U6_out_A']
    limits.require(load['U6']+c['increment_mA']/1000,i6)
    i7=load['U7']
    pos=i6+pin['U6']
    neg=i7+pin['U7']
    a=np.array([i4,pos-35.e-6,35.e-6])
    ip,ineg=(c['meter']['load_A'][k]for k in ('IP','IN'))
    limits.require(a.sum()+profile['other_raw_A']['positive'],ip)
    limits.require(neg+profile['other_raw_A']['negative'],ineg)
    # The unassigned positive demand stays at the source. It has no approved terminal on this board.
    drops=np.asarray(d['positive']['terminal_ohm'])@a
    factor=np.array([a[i]*a[j]for i,j in d['positive']['elements']])
    power=foil@factor
    assert np.min(power)>-1.e-13 and abs(power.sum()-a@drops)<1.e-9
    assert np.min(drops)>0
    rneg=rules['NEG_RAW']
    raw=dict(current_A=a.tolist(),regulator_A=float(a.sum()),remaining_A=profile['other_raw_A']['positive'],
        branch_V=drops.tolist(),local_power_W=float(a@drops),trace_only_V=c['positive_V'][0]-drops[1],
        negative_A=neg,negative_V=neg*rneg,negative_W=neg**2*rneg,full_feed_A=ip,
        legacy_probe_exceeded=bool(sum(a)>d['limits']['CTRL_RAW']['probe_A']))
    assert max(max(drops),neg*rneg)*1000<d['limits']['CTRL_RAW']['target_mV']
    # Keep the existing all-aligned pole load as an upper estimate. Do not charge it against the 16 V bank twice.
    out={}
    for sign,i in [('+15V',i6),('-15V',i7)]:
        line=rules[sign]
        v=i*line
        screen=.001*d['limits'][sign]['target_mV']
        k=i+i6+i7
        body=dict(current_A=i,line_ohm=line,drop_V=v,foil_W=i*i*line,
                above_probe=i>d['limits'][sign]['probe_A'],joint_ceiling_ohm=(screen-v)/k,
                limit_first_mohm=1000*(screen-joints[-1]*k)/i)
        for name,r in zip(('normal','joint'),joints):
            body[name]=dict(drop_V=v+r*k,margin_V=screen-v-r*k,header_W=r*(i6*i6+i7*i7+(i6+i7)**2))
        out[sign]=body
    return dict(index=c['index'],extra_mA=c['increment_mA'],digest=c['digest'],mode=c['mode'],
        raw=raw,audio=out,source_valid=c['valid_input'],reference_V=c['positive_V'][0])


def run(folder,all_rows,verify):
    s=Supply(folder/'board')
    f=E/'source-39.json' if all_rows else CASES
    saved=read(f)
    assert all(saved['inputs'][k]==v for k,v in s.inputs.items())
    p=read(PATHS)
    assert all(sha(R.parent/k)==v for k,v in p['inputs'].items())
    with np.load(RAW,allow_pickle=False)as t:foil=t['enable'][:,4:]
    joints=probes()
    rr={name:x['results']['reduced']['mohm']/1000 for name,x in p['series'].items()}
    cases=saved['rows' if all_rows else 'cases']
    records=[calculate(c,s.currents['rows'][c['index']],p,foil,rr,joints)for c in cases]
    assert len(records)==(464 if all_rows else 8)
    if all_rows:
        reference,=[q for q in read(OUTPUT)['rows']if q['extra_mA']==39]
        assert check.diff(reference,records[61])<1.e-9
    summary={}
    for name in ('+15V','-15V'):
        rows=[q['audio'][name]for q in records if q['source_valid']]
        summary[name]=dict(above_load=sum(q['above_probe']for q in rows),count=len(rows),
            low_joint_ohm=min(q['joint_ceiling_ohm']for q in rows),
            min_at_trial_mohm=min(q['limit_first_mohm']for q in rows),
            **{state:dict(misses=sum(q[state]['margin_V']<0 for q in rows),top_V=max(q[state]['drop_V'] for q in rows)) for state in ('normal','joint')})
    files=[f,PATHS,RAW,Path(__file__),Path(installed.__file__),*[H/(k+'.py')for k in ('positions','contacts','runs','assign')]]
    data=dict(rows=records,inputs={str(x.relative_to(R.parent)):sha(x)for x in files},summary=summary,joints_ohm=list(joints),
        method='Compare isolated local losses with the original voltage budgets. Charge all regulator output current to J1102 and add the two rail currents in its common pin. A 50 mΩ contact is a sensitivity. Keep the historic bank delivery input separate from the regulator pin estimate. Count failed sources separately.',**HOLD)
    dest=DETAIL if all_rows else OUTPUT
    if verify:assert check.diff(read(dest),data)<1.e-10
    else:dest.write_text(json.dumps(data,allow_nan=False,separators=(',',':'),sort_keys=True)+'\n')
    print('local_rails.py',summary)


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]),'--all'in sys.argv,'--check'in sys.argv)
