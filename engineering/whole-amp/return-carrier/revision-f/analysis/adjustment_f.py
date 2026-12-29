"""Verify the F correction without using plane arrays. No playing or muted transfer credit."""
from pathlib import Path
from types import SimpleNamespace
from itertools import product
from math import isclose
import sys,json
import thermal_f as t
from thermal_f import m,read,sha,E,loads,inputs
from support_f import adjusted
OUT=E/'adjustment.json'


def collect(work):
    result={}
    used={}
    signals=read(E/'signal-nominal.json')
    sample=SimpleNamespace(items={key:SimpleNamespace(terminals=r['sinks'])for key,r in signals['groups'].items()})
    for code,khz in product(loads.CODES,loads.FREQUENCIES):
        signal=None
        if code!='idle':
            _,signal,tag,_=loads.first.ex.record(work,code,khz)
            used[code+'-'+str(khz)]=tag
        for stress,kind in product((False,True),loads.MODES):
            op,ctrl=adjusted(signal,stress,kind)
            base,_=inputs.support.baseline(signal,stress,kind)
            paths=inputs.currents(sample,op,ctrl,signal)
            x=op['transfer']
            assert isclose(op['support_W']['U1']-x['R18_W'],base['support_W']['U1'])
            assert op['U2_pin_W']==base['U2_pin_W'] and op['U1_A']>=0.
            residual=op['support_rail_A']*15+op['J1_import_W']-op['external_contacts_W']-sum(op['support_W'].values())-op['U2_pin_W']
            assert abs(residual)<1.e-12
            assert paths['LINP'][0,0]==paths['AC_P'][0,0] and paths['R1_TOP'][0,0]==x['divider_A']**2
            assert not any(paths[key].any()for key in ('LINN','AC_N','BIAS5'))
            if signal:
                rin,c10=signal['fit']['corner']['after'][-2:]
                v=op['U1_Vpk']
                z=rin+x['resistance_ohm']+1/(2j*m.np.pi*op['Hz']*c10)
                assert isclose(.5*rin*(v/abs(z))**2,op['U2_signal_input_W'])
            result[f'{code}-{khz}-{int(stress)}-{kind}']={**x,'residual_W':residual,
                'U1_rms_A_to_R18':float(paths['AC_P'][0,0]**.5),'J1_Vpk':op['J1_Vpk'],'U1_Vpk':op['U1_Vpk']}
    assert len(result)==72
    files=[Path(__file__),Path(t.__file__),Path(inputs.__file__),Path(inputs.support.__file__),
          E/'signal-nominal.json',m.PROOF/'seal.json']
    return dict(sources={p.name:sha(p)for p in files},traces=used,inputs=loads.sources(),cases=result,
        hardware_verified=False,operation_authorized=False,release=False)


if __name__=='__main__':
    assert __debug__
    with t.adapted():
        doc=collect(m.Cache(sys.argv[1]))
        if '--check'not in sys.argv:OUT.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
        assert doc==read(OUT)
        items=list(doc['cases'].values())
        for key in ('divider_A','R18_W','contact_W','signal_correction','U1_rms_A_to_R18'):
            print('adjustment_f.py',key,min(x[key]for x in items),max(x[key]for x in items))
