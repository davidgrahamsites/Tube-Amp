"""Bound combinations of sink resistance and joint loss. Work only on six by six matrices."""
from itertools import product
from math import comb
import numpy as np
from network import TABS, peak


def control_points(samples):
    """Convert values of a degree-n polynomial at n+1 equally spaced points to Bernstein form."""
    n = len(samples)-1
    grid = np.linspace(0.,1.,n+1)
    basis = np.array([[comb(n,j)*x**j*(1-x)**(n-j) for j in range(n+1)] for x in grid])
    stacked = np.stack(samples)
    coeff = np.linalg.solve(basis,stacked.reshape(n+1,-1))
    assert np.max(abs(basis@coeff-stacked.reshape(n+1,-1))) < 1.e-9
    return coeff.reshape(stacked.shape)


def interval(model, lower, upper, extra):
    """Bound every case in the continuous box, including four independent joint increases."""
    a,b,m = lower
    A,B,M = upper
    assert 0. <= m < M < min(a,b) and a < A and b < B
    air_floor = np.array([b-M, a-M])/(A*B) - model.rad
    assert min(air_floor) > 0
    overall = np.full((len(model.loads.nodes),4), -np.inf)
    minimum_determinant = np.inf
    winner = {}
    worst = -np.inf
    max_reciprocity = 0.
    max_check = 0.
    # Each diagonal variable occurs in just one column of I + E D.
    # Mutual transfer occurs in two columns. Three samples recover its quadratic.
    for x,y,*contacts in product((a,A),(b,B),*((0.,extra),)*4):
        trials, determinants = [], []
        for mutual in (m, (M+m)*.5, M):
            temps, h, det = model.branch((x,y,mutual), np.array(contacts))
            max_reciprocity = max(max_reciprocity, float(abs(h-h.T).max()))
            assert np.linalg.eigvalsh(h).min() > 0.
            if len(set(contacts)) == 1:
                ref, result = model.compare((x,y,mutual),contacts[0])
                max_check = max(max_check, result['project_delta_K'],float(abs(temps-ref).max()))
            trials.append((temps[:,2:]-model.air)*det)
            determinants.append(det)
        den = control_points(determinants)
        num = control_points(trials)
        minimum_determinant = min(minimum_determinant, float(den.min()))
        assert min(den) > 0.
        # For positive denominator coefficients, every temperature lies below
        # the largest coefficient ratio in its own row and column.
        bound = num/den[:,None,None]+model.air
        overall = np.maximum(overall,bound.max(axis=0))
        if bound.max() > worst:
            j,i,k = np.unravel_index(bound.argmax(),bound.shape)
            worst = float(bound.max())
            winner = dict(**model.loads.describe(i), device=TABS[k], SK624_K_W=x, SK426_K_W=y,
                          mutual_control=int(j), contact_addition_K_W=contacts)
    assert max_reciprocity < 1.e-7 and max_check < 1.e-7
    by_tap = {str(tap):float(overall[model.loads.mask(tap=tap)].max()) for tap in (120,220)}
    return dict(lower_K_W=lower,upper_K_W=upper,independent_contact_addition_K_W=[0.,extra],
                combinations=64, mutual_samples_each=3, min_determinant=minimum_determinant,
                min_remaining_air_W_K=air_floor.tolist(), max_reciprocity_K_W=max_reciprocity,
                max_reference_delta_K=max_check, peak_bound_C=worst, spare_K=model.goal-worst,
                bound_by_tap_C=by_tap, controlling_coefficient=winner)


def crossing(model, mask, path, start, end, degree):
    """Bracket the first 97 C crossing. Certify the preceding interval separately."""
    def result(x):
        t,_,det = model.branch(*path(x))
        return t,det
    def gap(x):
        return model.goal-float(result(x)[0][mask,2:].max())

    assert gap(start)>0. and gap(end)<0.
    a,b = start,end
    for _ in range(30):
        mid = (a+b)/2
        if gap(mid) >= 0.: a = mid
        else: b = mid
    root = (a+b)/2
    before,after = root-.00001,root+.00001
    margins,dets = [],[]
    for value in np.linspace(start,before,degree+1):
        t,det = result(value)
        margins.append(det*(model.goal-t[mask,2:]))
        dets.append(det)
    guard = float(control_points(margins).min())
    assert guard > 0. and control_points(dets).min() > 0.
    assert gap(before) > 0. and gap(after) < 0.
    pair,delta = path(root)
    test,check = model.compare(pair,delta)
    i,ref,hot = peak(test,mask)
    assert abs(hot-model.goal) < 1.e-6
    return dict(crossing=root, start=start, additional_room=root-start,
                delta_K_W=delta, pair_K_W=list(pair), limiting=ref, **model.loads.describe(i),
                below_K=gap(before), above_K=-gap(after), bracket_half_width=.00001,
                max_abs_check_K=check['project_delta_K'],reciprocity_K_W=check['response_reciprocity_K_W'],
                node_residual_W=check['node_residual_W'], prelimit_min_weighted_margin=guard)


def boundaries(model, pair, added):
    """Hold all other conditions fixed at their simultaneous design values."""
    a,b,m = pair
    routes = dict(
        SK624=(lambda x:((x,b,m),added),a,2.,1),
        SK426=(lambda x:((a,x,m),added),b,4.,1),
        coupling=(lambda x:((a,b,x),added),m,.94,2),
        all_joints=(lambda x:((a,b,m),x),added,1.,4),
        both_sinks=(lambda x:((a+x*(2.-a),b+x*(3.5-b),m),added),0.,1.,2))
    return {label:{name:crossing(model,model.loads.mask(direct=direct),*param)
                   for name,param in routes.items()}
            for label,direct in (('projection',False),('direct',True))}
