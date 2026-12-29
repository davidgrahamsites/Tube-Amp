"""Run the fixed 9 mV drive with the same omitted zero-voltage terms. Preserve all originals."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import sys
import speaker_level as level
import zero_charge as zero
from rating_source import model_at,digest
from rating_windows import E,read,sha
import speaker_limits as limits
from speaker_cases import choose


def identity(folder,line):
    q=limits.inputs()[line]
    rec=read(E/f'combined-offCguard-{line}.json')
    seed=rec['runs'][-1]['initial_slow_nodes_V']
    _,base=model_at(folder,line)
    cut=zero.strip_zero(base)
    assert digest(base,9.,seed)==q['sha256']['level']
    assert digest(cut,rec['drive_mVpk'],seed)==q['sha256']['zero']
    return dict(full=q['full'],reduced=q['reduced'],base=q['sha256']['level'],
                expected=digest(cut,9.,seed),block=zero.DIGEST)


def run(folder,line,preview=False):
    ref=identity(folder,line)
    target=E/f'levelz-guard-{line}.json'
    print('zero_level.py',line,ref['expected'],flush=True)
    if preview:return
    def fixture(*args):
        full=zero.BASE(*args)
        reduced=zero.strip_zero(full)
        assert level.p.fixture_hash(full)==ref['full'] and level.p.fixture_hash(reduced)==ref['reduced']
        return reduced
    with TemporaryDirectory(dir=folder) as scratch:
        home=Path(scratch)
        name=f'combined-offCguard-{line}.json'
        (home/name).symlink_to((E/name).resolve())
        with patch.object(level,'E',home),patch.object(level,'NAME','driverZ'),\
             patch.object(level.driver,'fixture',fixture),redirect_stdout(StringIO()):
            level.run(folder,line)
        result=read(home/f'level-guard-{line}.json')
    assert all(r['applied_deck_sha256']==ref['expected'] for r in result['trials'])
    for f in [Path(__file__),Path(zero.__file__),Path(__file__).with_name('rating_source.py')]:
        result['hashes'][f.name]=sha(f)
    result.update(zero_charge=ref,variant='Same fixed input and cable. Omit C02 only in each of the two checked Cgd subcircuits.')
    target.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    row=case(line,limits.inputs()[line])
    print(row['kind'],line,row['final']['real_W'],row['maximum_voltage_THD_pct'],flush=True)


def case(line,source):
    target=E/f'levelz-guard-{line}.json'
    value=read(target)
    proof=read(E/'levelz-source.json')
    assert not proof['release'] and not proof['hardware_verified']
    limits.files(proof['hashes'])
    row,=[r for r in proof['rows'] if r['line_V']==line]
    links=value['zero_charge']
    assert links==row['identity'] and links['base']==source['sha256']['level']
    assert links['block']==zero.DIGEST and links['full']==source['full'] and links['reduced']==source['reduced']
    ident=deepcopy(source)
    ident['sha256']['level']=links['expected']
    v=limits.case('level',line,ident,doc=value)
    v.update(kind='levelz',file=target.name,sha256=sha(target))
    return v


def inputs(folder):
    from rating_windows import LINES
    paths=[Path(__file__),Path(zero.__file__),Path(level.__file__),Path(__file__).with_name('rating_source.py'),
           E/'output-source.json']
    rows=[dict(line_V=n,identity=identity(folder,n)) for n in LINES]
    assert all(q['identity']['base']!=q['identity']['expected'] for q in rows)
    doc=dict(release=False,hardware_verified=False,rows=rows,hashes={f.name:sha(f) for f in paths})
    (E/'levelz-source.json').write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
    print(len(rows),'reduced 9 mV cases identified. No run implied.')


if __name__=='__main__':
    if sys.argv[2]=='--inputs':inputs(Path(sys.argv[1]))
    else:run(Path(sys.argv[1]),choose(sys.argv[2]),'--preview' in sys.argv)
