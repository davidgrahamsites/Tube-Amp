"""Fill the second half of the existing bridge cache. Check the machine against prior replay results."""
from pathlib import Path
from platform import machine
from time import process_time
from unittest.mock import patch
import sys
import rectifiers as r
from rectifiers import read,sha,dump,aux


def compare(old,fresh):
    assert fresh['model_hash']==old['model_hash']
    assert abs(fresh['rms_A']-old['rms_A'])<1.e-5
    for item,keys in (('diode',('steady_W','rms_A','mean_A')),('reservoir',('esr_W','rms_A')),('bus',('rms_A','relative_cross'))):
        for name,v in old[item].items():
            for key in keys:
                assert abs(fresh[item][name][key]-v[key])<2.e-5,(item,name,key,fresh[item][name][key],v[key])


def run(directory):
    stamp=process_time()
    ref=read(aux.SOURCE)
    inputs={p.name:sha(p) for p in aux.INPUTS}
    assert all(inputs.get(k)==v for k,v in ref['hashes'].items())
    rows=ref['rows']
    folder=directory/'thermal-rectifier'
    header=dict(source_hash=sha(aux.SOURCE),reader_hash=sha(Path(r.__file__)))
    cache=lambda q:folder/(q['digest'][:24]+'.json')
    distinct={}
    for q in rows:distinct.setdefault(q['digest'],q)
    assert len(distinct)==336
    main=list(distinct.values())
    todo=[rows[325],*main[::-1]]
    manifest=aux.TRIAL.trial_manifest()
    count=0
    with patch.object(aux.TRIAL,'trial_manifest',lambda:manifest):
        for i in (272,453,102):
            q=rows[i]
            path=cache(q)
            original=read(path)
            assert original['inputs']==header
            replay=r.play(q)
            compare(original['result'],replay)
            print('rectifier_jobs.py',i,machine(),'control',replay['rms_A'],process_time()-stamp,flush=True)
        for q in todo:
            path=cache(q)
            if path.is_file():continue
            if len(list(folder.glob('*.json')))>=326:break
            result=r.play(q)
            assert result['model_hash']==q['digest']
            if path.is_file():
                compare(read(path)['result'],result)
                continue
            target=path.with_suffix('.working')
            dump(target,dict(inputs=header,result=result,cache=dict(machine=machine(),reader=sha(Path(__file__)))))
            if path.exists():
                compare(read(path)['result'],result)
                target.unlink()
            else:
                target.replace(path)
                count+=1
                if count%5==1:print('rectifier_jobs.py',count,q['index'],q['line_V'],process_time()-stamp,flush=True)
    print('rectifier_jobs.py complete',count,flush=True)


if __name__=='__main__':run(Path(sys.argv[1]))
