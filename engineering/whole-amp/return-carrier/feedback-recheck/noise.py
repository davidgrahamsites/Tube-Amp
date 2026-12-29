"""Thermal voltage of R219 and R220 only. All other noise generators are excluded."""
import probe as p
from probe import h,ti,np,sp

KB=1.380649e-23
OUTPUTS=('EQMID','EQ_OUT','LINP_minus_LINN')
TEMPERATURES=(25,100)


def response(deck,lib,ref,ppd=200,current=False):
    """Keep both loops connected. Inject a unit series voltage or its Norton equivalent."""
    line,=[s for s in deck if s.startswith(ref+' ')]
    _,a,b,r=line.split()
    assert r=='499'
    d=deck[:]
    if current:
        d.append(f'Itest {b} {a} DC 0 AC {1/float(r):.16g}')
    else:
        d[d.index(line)]=f'{ref} inside {b} {r}'
        d.append(f'Vtest {a} inside DC 0 AC 1')
    net,_=p.circuit(d,lib,stimulus='noise')
    ti.load(net)
    sp.cmd('op')
    ti.verify_dc({n:float(sp.vector(f'v({n})')[-1]) for n in ti.NODES})
    sp.cmd(f'ac dec {ppd} 20 20k')
    f=np.real(sp.vector('frequency'))
    assert len(f)==3*ppd+1 and np.allclose(f[[0,-1]],[20,20000])
    mid,out,linp,linn=[np.array(sp.vector(f'v({k})')) for k in ('eqmid','eq_out','linp','linn')]
    ti.clear()
    return f,np.array([mid,out,linp-linn])


def band(f,z):
    squared=np.abs(z)**2
    return np.sum((squared[:,1:]+squared[:,:-1])*.5*np.diff(f),axis=1)


def vector(values):
    return dict(zip(OUTPUTS,values.tolist()))


def run(parts,area,old,lib):
    rows=[]
    for state in p.STATES:
        d=h.fixture(parts,area,state)
        results={}
        for ref in ('R219','R220'):
            f,z=response(d,lib,ref)
            fi,zi=response(d,lib,ref,current=True)
            ff,zf=response(d,lib,ref,400)
            assert np.array_equal(f,fi)
            err=float(np.max(np.abs(z-zi)/np.maximum(np.abs(z),1e-14)))
            # Include no other excess, input or reference sources in this sum.
            width=band(ff,zf)
            change=float(np.max(abs(np.sqrt(band(f,z)/width)-1)))
            assert err<1e-5 and change<.0001,(err,change)
            results[ref]=dict(equivalent_band_Hz=vector(width),max_Norton_fraction=err,
                              max_grid_fraction=change)
        values=[]
        for temp in TEMPERATURES:
            variance={}
            for ref in results:
                power=4*KB*(temp+273.15)*float(parts[ref]['value'])
                variance[ref]=power*np.array(list(results[ref]['equivalent_band_Hz'].values()))*1e18
            values.append(dict(resistor_C=temp,R219_nVrms=vector(np.sqrt(variance['R219'])),
                R220_nVrms=vector(np.sqrt(variance['R220'])),
                total_nVrms=vector(np.sqrt(variance['R219']+variance['R220']))))
        rows.append(dict(**p.key(state),transfers=results,results=values))
    return dict(files=h.sources('noise.py'),k_J_K=KB,model_C=25,R_ohm=499,
                band_Hz=[20,20000],points=1201,method='series voltage, independent white sources',
                rows=rows)


if __name__=='__main__':
    print('feedback-recheck noise.py',flush=True)
    p.script(run,'noise.json')

