"""Verify retained results, limiting rows and charge proof without rerunning the full sweep."""
import json,sys,subprocess,hashlib
from pathlib import Path
import allowance,proof
HERE=Path(__file__).resolve().parent
E=HERE/'evidence'
def job(script):
    data=subprocess.check_output([sys.executable,'-B',script],cwd=HERE)
    return json.loads(data)
def cold():
    out={}
    for file in sorted(E.glob('boot*.json')):
        x=json.loads(file.read_text())
        assert x['case']['end']==14 and x['samples']>200000 and x['limits_met'] and x['charge_screen']
        assert x['trial_sha256']==x['net_sha256'] and x['max_port_KCL_A']<2e-6
        assert 267<x['pre_end_V']<268 and min(x[k] for k in ('third_held_V','held_V','normal_permit_V'))>.99
        assert x['edge_max_V']<.33 and x['third_sense_V']<1 and x['run_sense']['9']<.64
        if x['config']['switch']!='pre':
            assert 1<x['pilot_V']<3 and x['max_signal_V']<.010 and x['peak_confirm']<.50 and x['min_regulator_V']>3.2
            assert x['max_dt']<=2e-6 and x['samples_window']>=10
        out[file.name]={k:x[k]for k in ('pre_end_V','third_held_V','samples_window','max_dt','pilot_V','pilot_pp_V','max_signal_V','min_regulator_V','config') if k in x}
    assert len([p for p in out if '-pre.' in p])==4
    gaps=json.loads((E/"incomplete.json").read_text())
    assert len(gaps)==10 and {(x["line_V"],x["mode"])for x in gaps}=={
        (v,m) for v in (132,242) for m in ("smooth","phase","delay","align","kcl")}
    assert all(x["last_samples_s"][-1]<14 and x["status"]=="incomplete" for x in gaps)
    assert set(k for k in out if k.endswith("-smooth.json"))=={
        "boot-108-60-smooth.json","boot-198-75-smooth.json"}
    assess_sensitivity()
    return out


def assess_sensitivity():
    rows = json.loads((E / "sensitivity.json").read_text())
    expected = {(trial,v,"smooth") for v in (108,132,198,242) for trial in ("cond","gear")}
    expected |= {(trial,v,mode) for v in (132,242) for trial in ("edge","gate") for mode in ("smooth","kcl")}
    assert len(rows) == len(expected)
    assert {(r["trial"],r["line_V"],r["mode"]) for r in rows} == expected
    for row in rows:
        final = row["last_samples_s"][-1]
        assert row["method"] == 11 and row["choke_ohm"] == (60 if row["line_V"] < 180 else 75)
        if row["trial"]=="cond" and row["line_V"]==108:
            assert final == 14 and row["status"]=="rejected" and "strictly" in row["reason"]
        else:
            assert final < 14 and row["status"]=="incomplete" and "Timestep too small" in row["reason"]
        if row["trial"]=="gear":
            assert 7.002166 < final < 7.002167 and "egate" in row["reason"]


def result():
    faults=job('faults.py')
    warm=job('loadcheck.py')
    control=proof.study()
    assert len(control)==9 and all(row['n']==64 and row['allowed']==(64 if g=='normal' else 0)for g,row in control.items())
    budget=allowance.costs()
    files=list(HERE.glob('*.py'))+[p for p in E.glob('*.json') if p.name!='summary.json']
    return dict(bench=False,release=False,shutdown=faults,continuity=control,loads=warm,cold=cold(),supply=budget,
        sha256={str(p.relative_to(HERE)):hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted(files)})
if __name__=='__main__':
    assert __debug__
    r=result()
    src=E/'summary.json'
    s=json.dumps(r,allow_nan=False,indent=1)+'\n'
    if sys.argv[1:]==['--save']:src.write_text(s)
    assert src.read_text()==s
    print(r['shutdown']['all'],r['loads'],len(r['cold']))
