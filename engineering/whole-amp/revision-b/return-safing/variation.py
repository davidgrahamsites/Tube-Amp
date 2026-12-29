"""Small linear sensitivity study. No power-stage simulation or changes to native values."""
from itertools import product
import numpy as np
import fitted


def response(parts,freq,series,ron,added_pf,park,package_pf=0.):
    s=2j*np.pi*freq
    ri,film=parts[-2:]
    z=1/(1/ri+1/park+s*(added_pf+package_pf)*1e-12)
    branch=series+ron+z
    return abs(z/branch*(s*film)/(s*film+1/park+1/branch))


def signals(fit,count,cap,spread):
    # Correlate the same installed resistance, package load and terminal capacitance through the fit.
    # Let one optical contact move in either direction. At the bound, let it reach either endpoint.
    a,b=fit['corner']['before'],fit['corner']['after']
    base=[response(q,f,499.,0.,0.,np.inf)for q,f in ((a,1000),(b,20000))]
    rows=[]
    max_r=spread.get("max_on",12.5)
    for rs,ron,drift,load,park,die in product((494.01,503.99),(0.,max_r),(-1.,1.),
                     (cap*.98,cap*1.02),(4.465e6,4.935e6),(0.,spread['package'])):
        low=rs/count
        after=min(max_r,max(0.,ron+drift*spread['switch']))
        cold=response(a,1000.,low,ron,load,park,die)/base[0]
        for sign in (-1.,1.):
            # Additional resistance movement is independent of initial selection.
            hot=response(b,20000.,low*(1+sign*spread['resistor']),after,
                load*(1+.0018*sign),park,die)/base[1]
            rows.append((cold,hot))
    return np.array(rows)


def trial(fits,levels,limits,grids,shifts,count,cap,spread,shunts):
    # Use a separating bound. The highest and lowest gain trends are bounded without storing all products.
    results=[]
    for i,(fit,grid)in enumerate(zip(fits,grids,strict=True)):
        f,options,extra=grid
        k=signals(fit,count,cap,spread)
        sg=1 if i==0 else -1
        target_min,target_max,w_min,w_max=1e6,0.,1e6,0.
        # Use paired models and shunt tolerance. A measured calibration is repeated for each assembly.
        extreme=np.full((len(shifts),len(options)),np.inf)
        nominal=shunts[i]
        for factor in ((.999,1.001)if nominal else (1.,)):
            for j in range(len(shifts)):
                cal=f['before'][j,:,None]*k[None,:,0]
                gain,target,w=fitted.gain_ratio(fit,i,cal,nominal*factor,spread['wiper'])
                res=levels[i]*gain*k[None,:,1]*f['after'][j,:,None]
                lower=np.min((res-limits[i])*sg,axis=1)
                extreme[j]=np.minimum(extreme[j],lower)
                target_min=min(target_min,float(target.min()))
                target_max=max(target_max,float(target.max()))
                w_min=min(w_min,float(w.min()))
                w_max=max(w_max,float(w.max()))
        results.append(dict(count=len(options)*len(k)*(2 if nominal else 1),
             margin=extreme.min(axis=1),target_ohm=[target_min,target_max],wiper_ohm=[w_min,w_max],
             by_board={b:extreme[:,[i for i,q in enumerate(options)if q[0]==b]].min(axis=1)
                     for b in fitted.BOARDS}))
    low,high=results
    minima=np.minimum(low['margin'],high['margin'])
    best=int(minima.argmax())
    def pair(idx):
        return [float(low['margin'][idx]*1000),float(high['margin'][idx]*1000)]
    return dict(series_count=count,cap_pF=cap,shunt_ohm=shunts,spread=spread,
         trials_per_step=sum(row['count']for row in results),shifts=len(shifts),
         best_delta_pF=float(shifts[best]),margin_mV=pair(best),uncorrected_mV=pair(int(np.argmin(abs(shifts)))),
         original_correction_mV=pair(int(np.argmin(abs(shifts+.3)))),
         passing_delta_pF=[round(float(q),3)for q in shifts[minima>0]],
         best_by_board_mV={board:[float(r['by_board'][board][best]*1000)for r in results]
                for board in fitted.BOARDS},
         target_ohm=[r['target_ohm']for r in results],wiper_ohm=[r['wiper_ohm']for r in results])
