"""Replay the original offline record tests without modifying any test or measurement."""
from reconcile import *
from platform import python_version
import numpy as np
def bench(check):
    jobs={'assembly':['register','verify'],
          'commission':['schedule','verify','test_budget','test_events','test_inhibit','test_pins',
                        'test_recovery','test_source','test_speaker','test_timing','test_winding']}
    files=[OLD/(s+'-blank.csv') for s in ('inspection','commissioning')]
    stamps={p.name:digest(p)for p in files}
    results=[]
    for area,scripts in jobs.items():
        for name in scripts:
            args=[]if (area,name)==('assembly','verify')else ['--check']
            path=OLD.parent/area/(name+'.py')
            run=subprocess.run([sys.executable,'-B',str(path),*args],cwd=path.parent,text=True,capture_output=True)
            if run.returncode:raise RuntimeError((path,run.stderr[-500:]))
            results.append(dict(area=area,script=path.name,sha256=digest(path),exit=run.returncode))
    assert stamps=={p.name:digest(p)for p in files}
    counts={}
    for f,n in zip(files,[2181,75]):
        rows=table(f)
        assert len(rows)==n==len({r['id']for r in rows})
        assert not any(v for row in rows for v in list(row.values())[6:])
        counts[f.name]=n
    write('record-check.json',dict(python=python_version(),numpy=np.__version__,tests=results,
       untouched=stamps,blank=counts,physical_results=0,release=False),check)
    print('bench_records.py',len(results),counts)
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in (['--save'],['--check'])
    bench(sys.argv[1]=='--check')
