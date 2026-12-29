"""Run a sealed D selection through the prior averaged or switching harness in its own cache."""
from pathlib import Path
from unittest.mock import patch
from contextlib import contextmanager
import sys
import design_d as d
from design_d import read,sha
import common
import switched

ROOT='t05-d'


def configure(work,tag):
    option,group=tag.split('-')
    book=read(d.TABLE)
    assert book['estimated_only'] and not book['hardware_verified']
    assert all(book['sources'][k]==h for k,h in d.inputs().items())
    assert book['sources']['search_d.py']==sha(d.ROOT/'search_d.py')
    data,= [v for v in book['entries']if v['option']==option]
    target=data['groups'][group]
    proof=read(d.FIELDS)
    version={**book['sources'],**{p.name:sha(p)for p in (Path(__file__),Path(common.__file__),Path(switched.__file__),d.TABLE)}}
    sub=work/ROOT/tag
    assert d.ROOT.parents[4] not in sub.resolve().parents
    sub.mkdir(parents=True,exist_ok=True)
    return sub,version,proof,target


@contextmanager
def selection(work,tag):
    sub,stamp,doc,target=configure(work,tag)
    option=tag.split('-')[0]
    def design(directory,record,choice,model,member):
        assert directory==sub and doc is record and choice is target and member in (1,2)
        assert (member,model) in {(row['member'],row['model'])for row in target['comparisons']}
        output,pcb=d.fixture(work,doc,option,member,model,target['offset_pF'])
        assert [pcb['Cf_bank_pF'],pcb['Cg_bank_pF']]==target['banks_pF']
        pcb['setting']=tag
        return output,pcb
    def basis(directory,key):
        assert key==tag and directory==sub
        return stamp,doc,target
    with patch.object(common,'design',design),patch.object(switched,'configuration',basis):
        yield sub,(stamp,doc,dict(table=target))


def run(work,case,verify):
    tag,kind,key=case.split(':',2)
    print('pilot_d.py',tag,kind,key,'check'if verify else 'solve',flush=True)
    with selection(work,tag) as (folder,basis):
        if kind=='pwm':switched.run(folder,tag+':'+key,verify)
        elif kind=='average':common.run(folder,basis,key,verify)
        else:raise ValueError(kind)


if __name__=='__main__':
    assert __debug__
    for case in sys.argv[2:]:
        if case!='--check':run(Path(sys.argv[1]),case,'--check' in sys.argv)
