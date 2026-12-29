"""Change one or both LC legs. Keep remeasured gain and unchanged trim as separate estimates."""
import numpy as np
import pair_ac as ac


def factor(side,parts):
    d,c=ac.forward(side['hz'],complex(*side['Y_S']),side['R_ohm'],*parts.T)
    return np.abs(d),np.abs(c/d)


def estimate(row,parts,calibrate):
    q=row['request']
    ref=np.array(ac.selected(q['L_uH'],q['C_nF']))
    dc,_=factor(row['initial'],ref)
    dh,_=factor(row['final'],ref)
    c,_=factor(row['initial'],parts)
    h,imb=factor(row['final'],parts)
    x=h/dh
    if calibrate:x=x*dc/c
    level=row['baseline_Vpk']*x
    lo,hi=row['limits_V']
    guard=np.minimum(level-lo,hi-level)
    return level,guard,imb,c/dc


def bound(rows,parts,calibrate):
    low=high=cm=None
    misses=0
    affected=0
    for row in rows:
        level,margin,imb,gain=estimate(row,parts,calibrate)
        misses+=int(np.sum(margin<0))
        affected+=int(margin.min()<0)
        def point(i):
            return dict(case=row['case'],legs=parts[i].tolist(),Vpk=float(level[i]),
                margin_V=float(margin[i]),common_to_diff=float(imb[i]),change_at_1k=float(gain[i]-1))
        if not low or low['Vpk']>level.min():low=point(level.argmin())
        if not high or high['Vpk']<level.max():high=point(level.argmax())
        if not cm or cm['common_to_diff']<imb.max():cm=point(imb.argmax())
    return dict(calibration=calibrate,minimum=low,maximum=high,largest_common=cm,
           points=len(rows)*len(parts),outside=misses,affected=affected,
           margin_V=min(low['margin_V'],high['margin_V']))


def sweep(rows,levels=(-1.,-.5,0.,.5,1.)):
    output=[]
    for ratio in (0.,1.,2.,5.,10.,25.,50.,100.):
        tol=np.array(ac.TIGHT)*ratio
        parts=ac.make(tol,levels) if ratio else np.array([ac.selected(*ac.NOMINAL)])
        for cal in (True,False):
            output.append(dict(multiple=ratio,tolerance=tol.tolist(),**bound(rows,parts,cal)))
    return output
