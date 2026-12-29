"""Bound the claim to the mutual term between two equal, aligned filaments."""
from math import asinh,hypot,pi,isclose
from scipy.integrate import quad
from sheet import read,E
import json,sys

def paired(z,d):
    # mm to nH. Integrate the Neumann kernel by the difference of depths.
    # This is only the shared vertical span of the two filaments.
    a=.2*(z*asinh(z/d)-hypot(z,d)+d)
    b=.2*quad(lambda x:(z-x)/hypot(x,d),0,z,epsabs=1e-13)[0]
    assert isclose(a,b,abs_tol=1e-12)
    return a

def evaluate():
    studies=json.loads((E/'studies.json').read_bytes())
    results={}
    for k,job in studies['boards'].items():
        b,h=read(k)
        assert h==job['source']
        stack={v.name:v.z_mm for v in b.stackup.copper}
        for case in job['cases']:
            prior,new=case['before'],case['after']
            m,n=prior['sheets']
            assert new['sheets']==[m,n] and new['center']==prior['center']
            z=abs(stack[m]-stack[n])
            ref=paired(z,prior['distance'])
            alt=paired(z,new['distance'])
            assert alt>ref>0
            nH=2*(alt-ref)
            results[prior['net']]=dict(span_mm=z,old_M_nH=ref,test_M_nH=alt,
                    two_M_difference_nH=nH,uV_per_mA_per_us=nH)
    assert len(results)==3
    return dict(cases=results,loop_inductance=False,edge_verified=False,measured=False)

if __name__=='__main__':
    assert __debug__
    r=evaluate()
    doc=json.dumps(r,indent=1,sort_keys=True,allow_nan=False)+'\n'
    target=E/'mutual.json'
    if sys.argv[1:]==['--save']:target.write_text(doc)
    assert target.read_text()==doc
    for k,v in r['cases'].items():print(k,v['span_mm'],v['two_M_difference_nH'])
