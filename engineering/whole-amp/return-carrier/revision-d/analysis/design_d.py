"""Join the T05-D board fields and installed resistor criteria to the existing carrier fixture."""
from pathlib import Path
from unittest.mock import patch
from functools import lru_cache
import json,sys
import numpy as np
from boundary_d import TIMING,E,ROOT,BOARD,FIELDS,scope
sys.path.insert(0,str(TIMING))
import resistor_screen as grades
import offset
from center import m,b,ad,rm,read,sha,ports
from board_spice import bound
from fit_model import drive as drive

# Every limit is on the assembled resistance at the calibration temperature.
OPTIONS={'catalog':'both','five':'selected R5','six':'selected R6','half':'selected 0.05','quarter':'selected 0.025'}
PROOF=ROOT.parent/'evidence'
BAND=drive.h.LIMITS
TABLE=E/'settings.json'
RECORD=TIMING/'evidence/offset.json'
CLAIMS={'hardware_verified':False,'operation_authorized':False,'release':False}


def inputs():
    files=[Path(__file__),ROOT/'boundary_d.py',ROOT/'field_d.py',FIELDS,PROOF/'seal.json',PROOF/'intent.json',
           TIMING/'board_spice.py',TIMING/'adjust.py',TIMING/'resistor_screen.py',TIMING/'center.py',
           TIMING/'offset.py',RECORD,ROOT.parents[1]/'resistor-grade/offers.json']
    return {**m.STAMP,**scope(),**{f.name:sha(f)for f in files}}


def records(work):
    check=read(PROOF/'seal.json')
    doc=read(FIELDS)
    assert doc['board']=='T05-D' and check['files'][BOARD.name]==sha(BOARD)
    assert all(doc['sources'][k]==v for k,v in scope().items())
    assert all(q[k]==value for q in (doc,check) for k,value in CLAIMS.items())
    assert [read(PROOF/'intent.json')[k]['fields']['China code'] for k in ('R5','R6')]==['C2692805','C47115530']
    with patch.object(offset.c,'FIELDS',FIELDS),patch.object(ad,'scope',scope):
        return offset.c.records(work)


def grade(option):
    ppm,errors=grades.OPTIONS[OPTIONS[option]]
    assert ppm==10
    return [v*.001 for v in errors]


@lru_cache(maxsize=170)
def pair(option,hz,cg):
    rows=grades.design(OPTIONS[option],hz,cg)
    for row in rows:
        initial=np.array(row['before'][:4])
        nominal=np.array(ad.nominal(cg)[:4])
        np.testing.assert_allclose(abs(initial/nominal-1),grade(option),rtol=1.e-9)
        np.testing.assert_allclose(abs((np.array(row['after'][:4])-initial)/nominal),.0006,rtol=1.e-9)
    return rows


def fixture(work,doc,option,member,model,adjustment):
    branches=ports(doc,model)
    old=bound.r.ends
    def select(key,hz,cf,cg):
        if key!='three':return old(key,hz,cf,cg)
        assert cf==1200.
        return pair(option,hz,cg)
    def fit(cg,selected):
        assert selected==branches
        return list(adjustment)
    with patch.object(bound.r,'ends',select),patch.dict(bound.r.SPEC,three=(5100,(10,)*4,784.)), \
         patch.object(ad,'load',return_value=branches),patch.object(ad,'fit',fit):
        (q,cal,deck),pcb=b.build(work,member,model,'local')
    np.testing.assert_allclose(q['allowance']['resistor'],[.0006]*4,rtol=0.,atol=1e-18)
    q['allowance']['installed_R3_to_R6']=grade(option)
    pcb.update(strategy='T05-D',acceptance=option)
    assert cal['transient']==rm.fixture_hash(deck) and deck.count('\nCpcb')==21
    return (q,cal,deck),pcb
