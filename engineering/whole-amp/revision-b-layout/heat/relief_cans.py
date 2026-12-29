"""Use the same two-capacitor heat calculation on the clearance candidate."""
from pathlib import Path
import sys
import gc
import can_paths as paths
import can_load as load
import relief_heat as revision
from plug_heat import inputs, sha, sha_bytes, hashes, read, dump, E

MODEL='clearance'
KEYS=('target:0.5:453-drive-64','shielded:0.5:453-drive-64')


def run(folder,job,verify):
    assert job in KEYS
    mode,h,tag=job.split(':')
    revision.inspect(folder,mode,h,tag)
    src=E/f'relief-{mode}-{h}-{tag}.json'
    doc=read(src)
    s,flag,extra=inputs(folder,tag)
    assert flag is None and sha_bytes(s.bridge)==doc['drive_hash']
    dest=E/f'cans-{MODEL}-{mode}-{h}-{tag}.json'
    result=E/f'relief-cans-{mode}.json'
    deps=[*extra,Path(__file__),src,revision.RECORD,load.DEST,*[Path(m.__file__) for m in
            (paths,load,revision,paths.bridge,paths.coupled,load.model,load.design)]]
    stamp=hashes(deps)
    if not verify:
        with revision.circuit(folder,h,mode)as p:
            m=paths.response(p,s,doc['row'])
        dump(dest,dict(layout=MODEL,inputs=stamp,condition=mode,h=float(h),signal=tag,pcb=doc['pcb_hash'],
             result=m,injected_W=paths.WATT,hardware_verified=False,release=False))
    q=read(dest)
    assert q['pcb']==doc['pcb_hash'] and not q['hardware_verified'] and not q['release']
    assert q['inputs']==stamp==hashes(deps)
    report=load.analyze(q,dest)
    parent,=[r for r in read(load.DEST)['models']
              if (r['mode'],r['pitch_mm'],r['layout'],r['signal'])==(mode,float(h),'spread',tag)]
    largest=0.
    for a,b in zip(parent['trials'],report['trials'],strict=True):
        assert all(a[k]==b[k] for k in ('esr_ohm','share_C29','lead_K_W','surface_fraction','heat_W'))
        largest=max(largest,*[abs(x-y) for x,y in zip(a['case_C'],b['case_C'])])
    answer=dict(model=report,max_case_change_K=largest,comparison=parent['file'],
         hardware_verified=False,release=False)
    if verify:assert read(result)==answer
    else:dump(result,answer)
    print('relief_cans.py',mode,report['case_at_full_C'],report['case_at_quarter_C'],largest,flush=True)


if __name__=='__main__':
    for job in sys.argv[2:]:
        if job!='--check':
            run(Path(sys.argv[1]),job,'--check'in sys.argv)
            gc.collect()
