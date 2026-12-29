"""Check capacitor heating and the change in forward heat at four cathode tabs."""
import numpy as np
from full_input import study, direct

CAPS = ('C201','C208')


def reservoir(row,meter,part):
    q = meter['reservoir'][part]
    esr = meter['esr_ohm']
    assert esr in (.012,.120)
    assert q['leakage_W'] >= 0. and q['rms_A'] > 0.
    study.same(esr*q['rms_A']**2,q['esr_W'])
    key = 'positive_V' if part == 'C201' else 'negative_magnitude_V'
    low,high = row[key]
    assert high > low > 0
    return dict(index=row['index'],tap=120 if row['line_V']<150 else 220,esr_ohm=esr,
                line_V=row['line_V'],capacitance_uF=meter['capacitance_uF'],**q,
                total_W=q['esr_W']+q['leakage_W'],raw_span_V=high-low)


def cap_group(samples):
    def extrema(which):
        selected = [s for s in samples if which(s)]
        return dict(n=len(selected),**{key:max(selected,key=lambda r:r[key])
                    for key in ('rms_A','total_W','raw_span_V')})
    return {'all':extrema(lambda s:True),
            **{str(tap):extrema(lambda s:s['tap']==tap) for tap in (120,220)},
            **{str(esr):extrema(lambda s:s['esr_ohm']==esr) for esr in (.012,.120)}}


def ripple(u, f):
    before = u['rectifier']['rows']
    fresh = f['rows']
    report = {}
    by_ref = {}
    for ref in CAPS:
        old = [reservoir(r,before[i],ref) for i,r in enumerate(u['limits']['rows'])]
        new = [reservoir(r,r['meter'],ref) for r in fresh]
        by_ref[ref] = new
        for a,b in zip(old,new,strict=True):
            for key in ('index','tap','line_V','esr_ohm','capacitance_uF'):
                assert a[key] == b[key]
        changes = {}
        for key in ('rms_A','esr_W','leakage_W','total_W','raw_span_V'):
            v = np.array([b[key]-a[key] for a,b in zip(old,new)])
            changes[key] = dict(min=float(v.min()),max=float(v.max()),
                                min_index=int(v.argmin()),max_index=int(v.argmax()))
        selected = {}
        for increment in (0,25,30,35):
            rows = [reservoir(r,r['meter'],ref) for r in u['direct']['rows']
                    if r['increment_mA']==increment]
            assert len(rows) == 8
            if increment == 30:
                assert all(r==new[r['index']] for r in rows)
            selected[str(increment)] = dict(max_rms=max(rows,key=lambda a:a['rms_A']),
                                      max_total=max(rows,key=lambda a:a['total_W']),
                                      max_span=max(rows,key=lambda a:a['raw_span_V']),
                                      at_453=next(r for r in rows if r['index']==453))
        report[ref] = dict(baseline=cap_group(old),full=cap_group(new),changes=changes,pilot=selected)
    return report,by_ref


def forward(meters):
    def field(key):
        return np.array([[r['diode'][ref][key] for ref in direct.DIODE] for r in meters])
    mean, rms, terminal = map(field,('mean_A','rms_A','steady_W'))
    assert (mean>0).all() and (rms>=mean).all() and (terminal>0).all()
    formula = .435*mean + .019*rms**2
    return np.maximum(terminal,formula),(formula>terminal).sum(axis=0).tolist()


def diode_tabs(u, f, bridge):
    """Bound the peak from the saved old peak for each device and all 464 power changes."""
    assert bridge['assignment'] == list(direct.DIODE) and bridge['jc_K_W'] == .7
    assert bridge['assumed_joint_K_W']==0.
    old,formula_old = forward(u['rectifier']['rows'])
    new,formula_new = forward([r['meter'] for r in f['rows']])
    delta = new-old
    trials = {}
    jc = bridge['jc_K_W']
    for name,model in bridge['models'].items():
        assert formula_old == model['forward_formula_exceeds_recorded']
        h = np.array(model['theta_tab_K_W'])
        assert h.shape==(4,4) and np.min(h)>0. and np.min(np.linalg.eigvalsh(h))>0.
        reciprocity = float(abs(h-h.T).max())
        assert reciprocity < 1e-5
        tab = delta@h.T
        die = tab + jc*delta
        peak, = [q for q in model['peak_trials'] if q['trial']=='higher_direct']
        study.same(peak['maximum_deck_sum_W'],float(old.sum(axis=1).max()))
        refs = {}
        for j,k in enumerate(direct.DIODE):
            prior = peak['ref_peaks'][k]
            i = prior['index']
            study.same(prior['power_W'],float(old[i,j]))
            study.same(prior['max_power_W'],float(old[:,j].max()))
            study.same(prior['junction_C'],prior['tab_C']+jc*prior['power_W'])
            lower = prior['junction_C'] + float(die[i,j])
            upper = prior['junction_C'] + float(die[:,j].max())
            study.same(lower,prior['tab_C']+float(tab[i,j])+jc*new[i,j])
            # The old maximum at a tab may have occurred away from its old die peak.
            # Subtract the smallest new die-to-tab drop for a valid upper bound.
            refs[k] = dict(old_peak_index=i, old_C=prior['junction_C'],
                     at_old_peak_tab_C=prior['tab_C']+float(tab[i,j]),
                     tab_upper_C=upper-jc*float(new[:,j].min()),
                     die_lower_C=lower,die_upper_C=upper,
                     max_rise_K=float(die[:,j].max()),max_rise_index=int(die[:,j].argmax()),
                     old_max_W=float(old[:,j].max()),new_max_W=float(new[:,j].max()))
            assert refs[k]['at_old_peak_tab_C'] <= refs[k]['tab_upper_C']+1e-9
        study.same(peak['maximum_C'],max(r['old_C'] for r in refs.values()))
        trials[name] = dict(old_C=peak['maximum_C'],refs=refs,reciprocity_K_W=reciprocity,
                            lower_C=max(v['die_lower_C'] for v in refs.values()),
                            upper_C=max(v['die_upper_C'] for v in refs.values()))
    return dict(forward_formula_dominates_old=formula_old,forward_formula_dominates_new=formula_new,
            forward_W_before=float(old.sum(axis=1).max()),forward_W_after=float(new.sum(axis=1).max()),
            j_to_tab_K_W=jc,models=trials),new
