"""Reconcile the two-sink heat ledger with the saved board responses."""
import numpy as np
from archive import Loads
from full_input import study
from network import NAMES, TABS, Ports, peak
from margins import interval, boundaries

SINKS = NAMES[:2]
BASE = [0,1,1,1]
TAPS = (120,220)


def series(rows, watts, u, matched=None):
    """Apply junction changes to both boards, plus six changed pad loads to the target only."""
    ids = np.array([r['index'] for r in rows])
    original = u['limits']['rows']
    delta = watts - np.array([[original[i]['upper_W'][k] for k in TABS] for i in ids])
    result = {}
    for key in ('target','shielded'):
        envelope = u[key]['cases']
        base = np.array([[envelope[i]['sink_C'][k] for k in SINKS] +
                         [envelope[i]['j_C'][k] for k in TABS] for i in ids])
        h = np.array(u['ports']['models'][key]['H'])
        temp = base + delta @ h[:,2:].T
        if matched is not None:
            compare = [[r['junction_only_C'][key][k] for k in TABS] for r in matched]
            np.testing.assert_allclose(temp[:,2:],compare,atol=1e-7,rtol=0.)
            if key == 'target':
                thermal = u['thermal']
                for ref in matched[0]['added_sources_W']:
                    unit = thermal['rows'][thermal['order'].index(['power',ref])]
                    vector = [unit['sink_K_W'][k] for k in SINKS]+[unit['chip_K_W'][k] for k in TABS]
                    change = np.array([r['added_sources_W'][ref] for r in matched])
                    temp += u[key]['condition']['to_board']*np.outer(change,vector)
                check = [[r['target_with_lands_C'][k] for k in TABS] for r in matched]
                np.testing.assert_allclose(temp[:,2:],check,atol=1e-7,rtol=0.)
        result[key] = temp
    return result


def starts(rows, t):
    n = len(rows)
    return Loads(t,np.array([r['index'] for r in rows]),np.array([r['tap'] for r in rows]),
                 np.array([r['line_V'] for r in rows]),np.full(n,30),np.ones(n,bool))


def two_sink(watts, pair, joint, air=70.):
    a,b,m = pair
    w = np.column_stack((watts[:,0],watts[:,1:].sum(axis=1)))
    sinks = air + w @ np.array([[a,m],[m,b]])
    junctions = sinks[:,BASE] + watts*joint
    return np.column_stack((sinks,junctions))


def grouped(t, rows, threshold=97.):
    """Save actual co-occurring maxima and keep independent sink peaks separate."""
    def statistics(mask):
        i, device, hot = peak(t, mask)
        miss = mask & (t[:,2:].max(axis=1)>threshold)
        return dict(n=int(mask.sum()), over=int(miss.sum()),
                    over_lines_V=sorted({rows[j]['line_V'] for j in np.flatnonzero(miss)}),
                    peak_C=hot, ref=device, index=rows[i]['index'], at_peak_C=dict(zip(NAMES,t[i].tolist())),
                    max_C=dict(zip(NAMES,t[mask].max(axis=0).tolist())),
                    peak_indices=dict(zip(NAMES,(int(rows[j]['index']) for j in
                                np.flatnonzero(mask)[t[mask].argmax(axis=0)]))))
    return {str(tap):statistics(np.array([r['tap']==tap for r in rows])) for tap in TAPS}


def thermal(old, u, f, projected, matched):
    rows = f['rows']
    prior = u['limits']['rows']
    w0 = np.array([[r['upper_W'][k] for k in TABS] for r in prior])
    wp = w0.copy()
    wp[:,2:] = [[r['U6_W'],r['U7_W']] for r in projected]
    w1 = np.array([[r['upper_W'][k] for k in TABS] for r in rows])
    baseline = series(rows,w0,u)
    expected = series(rows,wp,u)
    solved = series(rows,w1,u,matched)
    for key,t in expected.items():
        np.testing.assert_allclose(t, [[r[key+'_'+k+'_C'] for k in NAMES] for r in projected],
                                   atol=1e-8,rtol=0.)
    loads = starts(rows,solved['shielded'])
    model = Ports(old,loads)
    trial = old['trial']
    pairs,add = trial['pairs_K_W'],trial['contact_addition_K_W']
    ledger = {}
    groups = {}
    table = {}
    for name, board, pair in (('target','target','primary'),('restricted','shielded','restricted')):
        stages = {}
        for label,w,t in (('baseline',w0,baseline[board]),('projection',wp,expected[board]),('full',w1,solved[board])):
            simple = two_sink(w,pairs[pair],model.nominal,model.air)
            if label != 'projection':
                source = prior if label == 'baseline' else rows
                check = [[r['temperatures_C'][name][k] for k in TABS] for r in source]
                np.testing.assert_allclose(simple[:,2:],check,atol=1e-8,rtol=0.)
            stages[label] = dict(board=grouped(t,rows), lumped=grouped(simple,rows))
            table[name+'_'+label] = t
            if label != 'full':
                continue
            junction = simple[:,2:]
            study.same(float(junction.max()),f['totals']['hot_C'][name])
            for tap in TAPS:
                failures = f['by_tap'][str(tap)]['failures'][name]
                assert stages[label]['lumped'][str(tap)]['over'] == sum(failures.values())
            tab = (t[:,2:]-t[:,BASE])/model.nominal
            i = int(junction.max(axis=1).argmax())
            j = int(junction[i].argmax())
            path = model.nominal[j]
            base_change = t[i,BASE[j]]-simple[i,BASE[j]]
            across = path*(tab[i,j]-w[i,j])
            gap = t[i,j+2]-junction[i,j]
            study.same(gap,base_change+across)
            ledger[name] = dict(index=i,device=TABS[j],line_V=rows[i]['line_V'],path_K_W=float(path),
                                power_W=float(w[i,j]),board_tab_W=float(tab[i,j]),board_leads_W=float(w[i,j]-tab[i,j]),
                                lumped_base_C=float(simple[i,BASE[j]]),board_base_C=float(t[i,BASE[j]]),
                                lumped_C=float(junction[i,j]),board_C=float(t[i,j+2]),difference_K=float(gap),
                                base_shift_K=float(base_change),tab_drop_shift_K=float(across),
                                conditions=u[board]['condition'])
        groups[name] = stages

    combined = Loads(np.vstack([expected['shielded'],loads.nodes]),np.tile(loads.indices,2),
                     np.tile(loads.taps,2),np.tile(loads.lines,2),np.tile(loads.steps,2),
                     np.r_[~loads.direct,loads.direct])
    comparison = Ports(old,combined)
    cooling = {}
    for name,pair in pairs.items():
        if name=='restricted':
            t,_=model.compare(pair,0.)
            np.testing.assert_allclose(t,loads.nodes,atol=1e-7,rtol=0.)
            continue
        point = {}
        for increase in (0.,add):
            temperature,checks = model.compare(pair,increase)
            alone = two_sink(w1,pair,model.nominal+increase,model.air)
            point[str(increase)] = dict(by_tap=grouped(temperature,rows),checks=checks,
                                        all_power_through_tabs=grouped(alone,rows))
            table[name+'_'+str(increase)] = temperature
        if name in ('primary','lower_coupling'):
            point['independent'] = interval(model,trial['checked_intervals_lower_K_W'],pair,add)
            point['crossings'] = boundaries(comparison,pair,add)
        cooling[name] = point
    return dict(groups=groups, reconciliation=ledger, shielded_recalculation=cooling),table


def pilot(old,u):
    """Use only the eight original row numbers at each of four currents."""
    curves = {}
    details = {(r['index'],r['increment_mA']):r for r in old['u6']['direct']['rows']}
    for inc in old['trial']['increments_mA']:
        rows = [r for r in old['probes']['rows'] if r['increment_mA']==inc]
        assert len(rows) == 8
        inputs = [details[(r['index'],inc)] for r in rows]
        power = np.array([[r['upper_W'][k] for k in TABS] for r in rows])
        results = series(rows,power,u,inputs)
        curves[str(inc)] = {name:grouped(t,rows) for name,t in results.items()}
    return curves
