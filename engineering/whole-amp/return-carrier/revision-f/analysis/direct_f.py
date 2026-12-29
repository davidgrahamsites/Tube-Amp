"""Collect F at its installed trim. Match each fixture to its independent DC and AC checks."""
from pathlib import Path
from unittest.mock import patch
from contextlib import contextmanager
import sys
import pilot_f as f
from pilot_f import read,sha
sys.path.insert(0,str(f.d.TIMING))
import installed as rec
E=f.HERE/'evidence'
BIAS=E/'normal-bias.json'
CASES=rec.expected('D')


@contextmanager
def selection():
    with f.use_f(),patch.object(rec,'evidence',return_value=E),patch.object(rec,'expected',return_value=CASES):
        yield


def guard(row):
    assert row['board']=='T05-F'
    pcb=row['pcb']
    assert pcb['strategy']=='T05-F' and pcb['ac_input_reference'] and not pcb['muted_mode_covered']
    assert pcb['pair_ohm']==499. and pcb['open_C_pF']==150 and pcb['closed_J7_ohm']==1
    assert pcb['R17_ohm']==10000 and 110.6<row['fit']['trim_ohm']<4359.4
    doc=read(BIAS)
    assert doc['board']=='T05-F' and not doc['transition_covered']
    for loc in [f.BOARD,f.SEAL,f.WINDOW,Path(f.__file__)]:
        assert doc['code'][loc.name]==sha(loc)
    trial,=[a for a in doc['checks'] if a['setting']==row['setting']and a['model']==row['model'] and a['member']==row['member']]
    assert trial['fixture']==row['fit']['transient'] and trial['trim_ohm']==row['fit']['trim_ohm']
    return {p.name:sha(p)for p in [Path(__file__),Path(f.__file__),Path(f.e.__file__),f.WINDOW,BIAS]}


def capture(work,name):
    with selection():
        data=rec.capture(work,'F',CASES[name])
    data['sources'].update(guard(data))
    if name.endswith('refined'):
        source=E/'drive-half-all-1-pulse.json'
        base=read(source)
        assert base['fit']==data['fit'] and base['pcb']==data['pcb']
        a,b=[item['data']['switching']for item in [base,data]]
        data['refinement']=dict(baseline=sha(source),margin_change_mV=1000*(b['worst_V']-a['worst_V']),
           max_level_change_mV=1000*max(abs(v-u)for v,u in zip(a['levels_Vpk'],b['levels_Vpk'],strict=True)))
    return data


def collect(work):
    with selection():
        data=rec.collect(work,'F')
    for name in data['evidence']:
        row=read(E/('drive-'+name+'.json'))
        assert guard(row).items()<=row['sources'].items()
    assert len(data['evidence'])==9
    return data


if __name__=='__main__':
    assert __debug__
    work=Path(sys.argv[1])
    for key in sys.argv[2:]:
        if key=='--check':continue
        doc=collect(work)if key=='collect'else capture(work,key)
        target=E/('drive.json'if key=='collect'else 'drive-'+key+'.json')
        rec.issue(target,doc,'--check'in sys.argv)
