"""Use existing steady port responses for one identified set of supply measurements."""
from collections import Counter
import numpy as np
from archive import Loads
from network import Ports, TABS, peak
from full_heat import TAPS, grouped, series, two_sink
from margins import interval, crossing
from full_input import study, direct


def validated(u, rows, increment):
    """Fail closed before applying any regulated power envelope."""
    paths = study.validate(u)
    measured = []
    for row in rows:
        i = row['index']
        assert row['increment_mA'] == increment
        assert row['valid_input'] and 16 <= min(row['positive_V']) <= max(row['positive_V']) <= 27, i
        assert 17.5 <= min(row['negative_magnitude_V']) <= max(row['negative_magnitude_V']) <= 30
        assert 0 < row['rms_A'] <= 3.33 and row['U4_V']>=13 and row['U5_V']>=8
        assert 0 <= row['KCL_A'] < 1.e-5
        prior = study.predict(u,paths,i,study.match(u,i),increment/1000)
        measured.append(direct.compare(u,row,prior))
    return measured


def threshold(model, pair, added, tap):
    """Find 97 °C for this tap alone. Keep other variables at upper endpoint values."""
    a,b,m = pair
    mask = model.loads.mask(tap=tap)
    paths = {
        'SK624':(lambda v:((v,b,m),added), a,4.,1),
        'SK426':(lambda v:((a,v,m),added), b,7.,1),
        'mutual':(lambda v:((a,b,v),added), m,.94,2),
        'common_mount':(lambda v:((a,b,m),v), added,4.,4)}
    result = {}
    for name,(route,start,end,degree) in paths.items():
        final = model.branch(*route(end))[0]
        high = peak(final,mask)[2]
        if high > model.goal:
            result[name]=crossing(model,mask,route,start,end,degree)
        else:
            result[name]=dict(crossing=None,endpoint_K_W=end,endpoint_peak_C=high)
    return result


def point(model, rows, w, pair, add):
    board,checks=model.compare(pair,add)
    tab=two_sink(w,pair,model.nominal+add,model.air)
    groups=grouped(board,rows)
    for tap in TAPS:
        i,_,_=peak(board,model.loads.mask(tap=tap))
        groups[str(tap)]['flows']=model.witness(i,board[i],pair,add)['path_W']
    return dict(board=groups,all_tabs=grouped(tab,rows),checks=checks),board


def restricted_comparison(model, rows, w, pair, board):
    """Match the two paths by deck. Count each failed board condition once."""
    simple = two_sink(w,pair,model.nominal,model.air)
    u6 = TABS.index('U6')
    path = float(model.nominal[u6])
    result = {}
    for tap in TAPS:
        mask = model.loads.mask(tap=tap)
        i,_,_ = peak(board,mask)
        r = rows[i]
        assert r['index'] == int(model.loads.indices[i])
        assert r['digest'] == r['meter']['model_hash']
        study.same(r['temperatures_C']['restricted']['U6'], simple[i,2+u6])
        power = r['upper_W']['U6']
        flow = float((board[i,2+u6] - board[i,1])/path)
        base_drop = float(simple[i,1] - board[i,1])
        contact_drop = (power-flow)*path
        drop = float(simple[i,2+u6] - board[i,2+u6])
        study.same(base_drop + contact_drop, drop)
        paths = {}
        for label,t in [('all_tabs',simple),('board',board)]:
            over = mask[:,None] & (t[:,2:] > model.goal)
            bad = [rows[j] for j in np.flatnonzero(over.any(axis=1))]
            paths[label] = dict(U6_C=float(t[i,2+u6]), SK426_C=float(t[i,1]),
                over_by_device=dict(zip(TABS,over.sum(axis=0).tolist(),strict=True)),
                rows_over=[v['index'] for v in bad], distinct_decks_over=len({v['digest'] for v in bad}))
        result[str(tap)] = dict(index=r['index'], source_index=r['source_index'], digest=r['digest'],
            line_V=r['line_V'], mode=r['mode'], U6_out_A=r['U6_out_A'], U6_W=power,
            U6_path_K_W=path, board_U6_tab_W=flow, board_U6_lead_W=power-flow,
            cooler_base_K=base_drop, smaller_tab_rise_K=contact_drop, difference_K=drop, **paths)
    return result


def compare_run(data,u,rows,matched,record):
    """Use the original board index after deduplicating circuit runs."""
    trial = data['trial']
    extra = trial['contact_addition_K_W']
    w=np.array([[r['upper_W'][k] for k in TABS] for r in rows])
    direct_t=series(rows,w,u,matched)
    loads=Loads(direct_t['shielded'],*(np.array([r[k] for r in rows]) for k in
                ('index','tap','line_V','increment_mA')),np.ones(len(rows),bool))
    model=Ports(data,loads)
    endpoints={'target_full':direct_t['target'],'restricted_full':loads.nodes}
    results={'target':grouped(direct_t['target'],rows)}
    pairs=trial['pairs_K_W']
    for key,pair in pairs.items():
        out={}
        for add in (0.,extra):
            meta,t=point(model,rows,w,pair,add)
            out[str(add)] = meta
            endpoints[f'{key}_{add}']=t
        if key=='restricted':
            np.testing.assert_allclose(endpoints['restricted_0.0'],loads.nodes,atol=1.e-7,rtol=0)
            out['same_row'] = restricted_comparison(model,rows,w,pair,loads.nodes)
        if key in ('primary','lower_coupling'):
            out['interval']=interval(model,trial['checked_intervals_lower_K_W'],pair,extra)
            out['crossings']={str(tap):threshold(model,pair,extra,tap) for tap in TAPS}
            for tap,limit in out['interval']['bound_by_tap_C'].items():
                assert limit+1.e-8>=out[str(extra)]['board'][tap]['peak_C']
        results[key]=out
    # Verify all eight recorded tap/line failure histograms, including the legacy coupling case.
    for key,pair in {**{k:pairs[k] for k in ('earlier','restricted')},
                     'target':pairs['primary'],'coupled':[1.,2.,.8]}.items():
        t=two_sink(w,pair,model.nominal,model.air)
        np.testing.assert_allclose(t[:,2:],[[r['temperatures_C'][key][k] for k in TABS] for r in rows],
                                   atol=1.e-8,rtol=0)
        if record is not None:
            study.same(float(t[:,2:].max()),record['totals']['hot_C'][key])
            for tap in TAPS:
                bad=Counter(str(r['line_V']) for i,r in enumerate(rows)
                            if r['tap']==tap and max(t[i,2:])>model.goal)
                assert dict(bad)==record['by_tap'][str(tap)]['failures'][key]
    return results,endpoints
