"""Repeat the full comparison with the alternate capacitor sum and same B1 gain limits."""
from loaded import *

import compare
from unittest.mock import patch


def calculate(cg):
    assert cg in (780,781)
    bank=(1198,cg)
    def new_fit(*a,**kw):
        return calibrate(*a,**kw,bank=bank)
    def new_case(*a,**kw):
        return fixture(*a,**kw,bank=bank)
    with patch.multiple(compare,calibrate=new_fit,fixture=new_case):
        doc=compare.calculate()
    base=read(E/'tone.json')
    assert base['board']==doc['board'] and base['prior']==doc['prior']
    delta=[]
    for r,t in zip(base['rows'],doc['rows']):
        assert all(r[k]==t[k] for k in ['case','condition','presence_ohm','state'])
        delta.append((np.array(t['delta_dB']['fx_return'])-r['delta_dB']['fx_return']).tolist())
    paths=[Path(__file__),HERE/'refit.py',E/'tone.json']
    doc['files'].update({str(p.relative_to(WHOLE)):sha(p)for p in paths})
    doc.update(delta_vs_start_dB=delta,trial_pF=bank)
    return doc


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--check'],['--save'])
    for cg,name in ((781,'adjust'),(780,'limit')):
        store(name,calculate(cg))

