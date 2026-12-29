"""Compare D201 to D204 losses and send heat to the actual DPAK tab on Power and Control."""
from pathlib import Path
import gc
import sys
import numpy as np
from envelope import sources,source,collect,Problem,hashes,HERE,bank,E,LINES,TRIALS
from positions import geometry,positions
from paths import dump

D=['D201','D202','D203','D204']
RJC=.7
LEAK=[0.,.002,.0064]
DOC='https://www.st.com/resource/en/datasheet/stpst10h100sb.pdf#page=2'


def cathodes(p):
    board=p.m.net.boards['power']
    die=[]
    labels={}
    rows={v['ref']:v for v in positions().values()}
    for ref in D:
        assert rows[ref]['mpn']=='STPST10H100SB-TR'
        pads=geometry('power')[ref]['pads']
        tab,=[a for a in pads if a[0]=='2']
        assert sorted(a[0] for a in pads)==['1','2','3'] and sorted(tab[4:6])==[6.3,6.5] and tab[7]==0
        labels[ref]=dict(net=tab[1],xy=tab[2:4],width_height_mm=tab[4:6])
        k,a=board.contacts({'pads':[tab]})
        row=np.zeros(p.n)
        row[k]=a
        die.append(row)
    ports=np.array(die)
    assert np.allclose(ports.sum(axis=1),1.)
    return ports,labels


def statistics(p,rows,z,tab):
    # The thermal matrix is symmetric. Four unit loads resolve all diode tab responses.
    u=np.array([p.m.solve(t)[0] for t in tab])
    mat=u@tab.T
    assert max(abs(mat-mat.T).ravel())<1.e-5 and min(np.linalg.eigvalsh(mat))>0
    diode=[p.ids.index(k) for k in D]
    a=z.copy()
    a[:,diode]=0.
    other=a@np.vstack([p.deposit@u.T,p.t.matrix.T@u.T])
    x=bank()
    assert len(x)==len(z)==464 and all(y['index']==i for i,y in enumerate(x))
    def column(key):
        return np.array([[q['diode'][k][key] for k in D] for q in x])
    steady=column('steady_W')
    mean,rms,volts=[column(k) for k in ('mean_A','rms_A','reverse_steady_V')]
    assert abs(z[:,diode]-p.material[diode]*steady).max()<1.e-8
    assert min(mean.ravel())>0 and np.all(rms>mean)
    formula=.435*mean+.019*rms**2
    high=np.maximum(steady,formula)
    rows_out=[]
    names=['forward_model','st_formula','higher_direct','reverse_typical','reverse_high']
    trials=[steady,formula,high,high+volts*LEAK[1],high+volts*LEAK[2]]
    peak_checks=[]
    for name,watts in zip(names,trials,strict=True):
        temperature=p.air+other+watts@mat.T
        estimate=temperature+RJC*watts
        i,j=map(int,np.unravel_index(estimate.argmax(),estimate.shape))
        by_ref={}
        for m,k in enumerate(D):
            r=int(estimate[:,m].argmax())
            by_ref[k]=dict(index=r,tab_C=float(temperature[r,m]),junction_C=float(estimate[r,m]),
                   power_W=float(watts[r,m]),max_power_W=float(watts[:,m].max()),
                   case_to_die_K=float((watts[:,m]*RJC).max()),max_reverse_V=float(volts[:,m].max()))
        rows_out.append(dict(trial=name,ref=D[j],index=i,line_V=rows[i]['line_V'],maximum_C=float(estimate[i,j]),
            above_125_cases=int((estimate.max(axis=1)>125.).sum()),ref_peaks=by_ref,maximum_deck_sum_W=float(watts.sum(axis=1).max())))
        # Confirm the most stressed trial and the upper conduction case by full direct solves.
        if name in ('higher_direct','reverse_high'):
            right=source(p,a[i])+tab.T@watts[i]
            t,b=p.m.solve(right)
            error=max(abs(p.air+tab@t-temperature[i]))
            assert error<.0001 and abs(b['error_W'])<1.e-6
            peak_checks.append(dict(trial=name,index=i,error_K=float(error),net_error_W=b['error_W']))
    worst=int(np.argmax(high.sum(axis=1)))
    model_index=int(np.argmax(steady[:,0]))
    slope_max=1./np.max(np.linalg.eigvalsh(mat+np.eye(4)*RJC))
    return dict(theta_tab_K_W=mat.tolist(),worst_deck=worst,peak_trials=rows_out,direct_checks=peak_checks,
          forward_formula_exceeds_recorded=[int(a) for a in (formula>steady).sum(axis=0)],
          example=dict(index=model_index,ref=D[0],line_V=rows[model_index]['line_V'],mean_A=float(mean[model_index,0]),
              rms_A=float(rms[model_index,0]),reverse_V=float(volts[model_index,0]),loss_W=float(steady[model_index,0]),
              formula_W=float(formula[model_index,0])),equal_positive_slope_threshold_W_K=float(slope_max),
          points_above_70_V=int((volts>70).sum()),maximum_reverse_V=float(volts.max()))


def run(folder):
    deps=sources()+[Path(__file__),HERE/'envelope.py',E/'loss-rectifier.json']
    deps.extend(E/f'loss-waves-{v:g}-128.json' for v in LINES)
    expected=hashes(deps)
    report={}
    for option,pitch in [('target',1.),('shielded',1.),('target',.5)]:
        p=Problem(folder,pitch,TRIALS[option])
        rows,z,_,_=collect(p)
        tab,pads=cathodes(p)
        x=statistics(p,rows,z,tab)
        desc=f'{option}-{pitch:g}'
        report[desc]=x
        print('bridge_tab.py',desc,x['maximum_reverse_V'],[round(r['maximum_C'],4) for r in x['peak_trials']],flush=True)
        del p,rows,z,tab
        gc.collect()
    result=dict(inputs=expected,source=DOC,assignment=D,tabs=pads,jc_K_W=RJC,leakage_A=LEAK,models=report,
        assumed_joint_K_W=0.,scope='All package loss enters pad 2. Use a 70 C air reference. Compare two forward models on identical currents. The added leakage trials apply 125 C, 70 V pulsed data continuously at the peak reverse voltage. This is a sensitivity test, not an operating bound or a stability check. Exclude switching loss and startup.',
        release=False,hardware_verified=False)
    assert hashes(deps)==expected
    dump(E/'bridge-tab.json',result)


if __name__=='__main__':run(Path(sys.argv[1]))
