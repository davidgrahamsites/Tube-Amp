"""Recheck the two feedback resistors only. Compare against the matched H thermal study."""
from matrix import CHOSEN
import fixture as f
from fixture import ti,h,p,sp,np
OUT=('EQMID','EQ_OUT','LINP_minus_LINN')


def power(d,lib,ref,r,ppd,current=False):
    line,=[s for s in d if s.startswith(ref+' ')]
    _,a,b,value=line.split()
    assert float(value)==r
    if current:
        lines=d+[f'Itest {b} {a} DC 0 AC {1/r:.16g}']
    else:
        lines=[s.replace(line,f'{ref} inside {b} {r}') for s in d]
        lines.append(f'Vtest {a} inside DC 0 AC 1')
    net,_=p.circuit(lines,lib,stimulus='noise')
    ti.load(net)
    sp.cmd('op')
    ti.verify_dc({n:float(sp.vector(f'v({n})')[-1]) for n in ti.NODES})
    sp.cmd(f'ac dec {ppd} 20 20k')
    hz=np.real(sp.vector('frequency'))
    assert len(hz)==3*ppd+1 and np.allclose(hz[[0,-1]],[20,20000])
    mid,out,pos,neg=[np.array(sp.vector(f'v({k})')) for k in ('eqmid','eq_out','linp','linn')]
    ti.clear()
    gain2=np.abs(np.array([mid,out,pos-neg]))**2
    return np.sum(.5*(gain2[:,1:]+gain2[:,:-1])*np.diff(hz),axis=1)


def run(parts,area,lib):
    rows=[]
    original=f.PREV/'evidence/noise.json'
    before=h.read(original)
    for state,row in zip(p.STATES,before['rows']):
        assert all(row[k]==v for k,v in p.key(state).items())
        d=f.deck(parts,area,state,CHOSEN)
        transfer={}
        for ref,r in zip(['R219','R220'],CHOSEN):
            target=power(d,lib,ref,r,400)
            verify=power(d,lib,ref,r,200,True)
            transfer[ref]=dict(ohm=r,integral_Hz=target.tolist(),
                RMS_check=float(max(abs(np.sqrt(verify/target)-1))))
            assert transfer[ref]['RMS_check']<1e-4
        compare=[]
        for case in row['results']:
            t=case['resistor_C']
            factor=4*1.380649e-23*(273.15+t)*1e18
            result=np.sqrt(sum(factor*x['ohm']*np.array(x['integral_Hz']) for x in transfer.values()))
            compare.append(dict(resistor_C=t,K_nVrms=dict(zip(OUT,result.tolist())),H_nVrms=case['total_nVrms']))
        rows.append(dict(**p.key(state),transfers=transfer,levels=compare))
    files=f.source_files('matrix.py','noise.py')
    files[str(original.relative_to(h.g.WHOLE))]=h.digest(original)
    return dict(files=files,band_Hz=[20,20000],order=OUT,rows=rows)


if __name__=='__main__':
    print('feedback-response noise.py',flush=True)
    f.script(run,'noise')

