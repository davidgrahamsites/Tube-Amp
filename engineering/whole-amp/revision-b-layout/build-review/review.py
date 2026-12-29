"""Replay the fitted set, or check the original native receipts in place."""
from tempfile import TemporaryDirectory
from reconcile import *
from inventory import output
import extra_rules, native_jobs,templates,test_review,separate,reader_data
def common(work,root,check=True):
    kpy=os.environ['KPY'];tpy=os.environ['TPY']
    def execute(*args,env=None):
        subprocess.run(args,check=True,cwd=D,env=env)
    name=work/'geometry.json'
    execute(kpy,'-B','read_native.py',str(name))
    geo=read(name)
    run(root,geo,check)
    output(geo,check)
    test_review.verify(root,geo)
    separate.report(check)
    reader_data.save(check)
    viz=Path.home()/'Library/Caches/RenegadeEngineering/current/loopviz/src'
    for job,args in [('access.py',[str(name)]),('profiles.py',[])]:
        execute(tpy,'-B',job,*args,'--check',env=dict(os.environ,PYTHONPATH=str(viz)))
    templates.inspect(templates.TARGET)
    execute(sys.executable,'-B','bench_records.py','--check')
def replay():
    assert extra_rules.review()==read(E/'strict.json')
    with TemporaryDirectory(prefix='renegade-fitted-') as tmp:
        work=Path(tmp)
        root=native_jobs.run_all(work)
        common(work,root)
def quick():
    assert all(digest(BASE/n)==h for n,h in receipt()['candidate'].items())
    assert read(E/'boards.json')['source']==digest(L/'installed-heat/evidence/revised.json')
    assert len(table(E/'inspection.csv'))==449
    assert not any(any(q[k]for k in ['as_built','observed','evidence','date','reviewer','result'])for q in table(E/'inspection.csv'))
    assert not any(q['release']!='0'for q in table(E/'positions.csv'))
    templates.inspect(templates.TARGET)
    print('review.py',len(receipt()['candidate']),'native files verified')
if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--replay'],['--check'])
    if sys.argv[1]=='--replay':replay()
    quick()
