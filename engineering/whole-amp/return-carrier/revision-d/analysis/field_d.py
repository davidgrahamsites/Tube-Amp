"""Drive the established charge solver with the independently drawn T05-D board."""
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch
import sys,json
import model_d as native
from boundary_d import ROOT,TIMING,BOARD,E,FIELDS,scope
sys.path.insert(0,str(TIMING))
import field_report as report
from field_report import m,stress,ad,contract


@contextmanager
def use_d():
    native.identify()
    assert BOARD==native.BOARD
    with patch.object(m,'native',native),patch.object(m.c,'native',native), \
         patch.object(ad,'scope',scope),patch.object(contract,'scope',scope):
        assert m.scope()==scope()
        yield


def solve(work,group):
    if group=='material':
        root=work/'t05-stress'
        root.mkdir(exist_ok=True)
        with patch.dict(m.CASES,stress.TRIAL,clear=True):
            m.main(root,list(stress.TRIAL))
    else:
        fine=[k for k,v in m.CASES.items()if v[0]<=.025]
        other=[k for k in m.CASES if k not in fine]
        names={'coarse':other,'fine':fine}
        m.main(work,names[group])


def collect(work,check):
    data=report.collect(work)
    assert len(data)==25 and all(x['sources']['T05_Return.kicad_pcb']==native.sha(BOARD) for x in data.values())
    d=report.build(work)
    d['board']='T05-D'
    d['sources'].update({p.name:native.sha(p) for p in (Path(__file__),ROOT/'boundary_d.py',ROOT.parent/'evidence/seal.json')})
    ref=native.read(TIMING/'evidence/fields.json')
    assert ref['board']=='T05-C' and d['sources'][BOARD.name]!=ref['sources'][BOARD.name]
    area={k:v-ref['area_mm2'][k]for k,v in d['area_mm2'].items()}
    delta=native.read(ROOT.parent/'evidence/geometry.json')['front_copper_change_mm2']
    assert min(area['DIV'],area['SUM_LP'])>0 and abs(area['LP_IN'])<1.e-8 and abs(sum(area.values())-delta)<1.e-6
    d['difference_mm2']=area
    d['parent_sha']=native.sha(TIMING/'evidence/fields.json')
    if not check:FIELDS.write_text(json.dumps(d,allow_nan=False,separators=(',',':'))+'\n')
    assert native.read(FIELDS)==d
    print('field_d.py verified',len(data),area,d['fit'][0]['banks_pF'])


if __name__=='__main__':
    assert __debug__
    work=Path(sys.argv[1]).resolve()/'t05-d'
    assert ROOT.parents[4] not in work.parents
    work.mkdir(exist_ok=True)
    with use_d():
        for task in sys.argv[2:]:
            if task=='collect':collect(work,'--check' in sys.argv)
            elif task!='--check':solve(work,task)
