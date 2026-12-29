"""Retune only the sink branches of the shielded thermal network."""
import sys
import numpy as np
from archive import L

sys.path.insert(0, str(L/'heat'))
import sink_ports as original

NAMES = ('SK624','SK426','U4','U5','U6','U7')
TABS = NAMES[2:]
I = np.eye(6)


def paths(coefficients, mounting):
    """Map sink and joint heat flows to branch temperature differences."""
    a,b,m = coefficients
    assert min(a,b) > m >= 0 and min(mounting) > 0.
    d = np.diag(np.r_[a, b, mounting]).astype(float)
    d[1,0] = d[0,1] = m
    return d


class Ports:
    def __init__(self, data, loads):
        self.source = data['ports']['models']['shielded']
        self.h = np.array(self.source['H'])
        self.air = data['trial']['air_C']
        self.goal = data['trial']['junction_ceiling_C']
        assert data['device']['ambient_C'] == self.source['settings']['air'] == self.air == 70
        assert data['device']['limit_C'] == self.goal == 97
        assert list(NAMES) == original.NAMES
        self.old = self.source['settings']['coefficients']
        self.rad = np.array(self.source['exchange_W_K'])
        assert self.old == data['trial']['pairs_K_W']['restricted']
        self.contacts = np.array([data['device']['contact_K_W'][k] for k in TABS])
        self.case = np.array([data['device']['junction_to_case_K_W'][k] for k in TABS])
        np.testing.assert_allclose(self.contacts, [.75,1.,1.,.75])
        np.testing.assert_allclose(self.case, [3.,5.,3.,5.])
        self.nominal = self.contacts + self.case
        self.loads = loads
        self.rise = loads.nodes - self.air

        # B maps branch heat flows into the six nodes. The first two branches
        # describe the sink pair. The other four join a chip to its own sink.
        self.B = I.copy()
        self.B[0,2], self.B[1,3:] = -1., -1.
        self.U = np.linalg.inv(self.B)
        self.g0 = np.linalg.inv(self.h)
        d0 = paths(self.old, self.nominal)
        self.unmodified = self.g0 - self.B @ np.linalg.inv(d0) @ self.B.T
        self.e = self.U @ self.unmodified @ self.U.T
        self.forcing = self.rise @ self.g0.T
        assert np.linalg.eigvalsh(self.h).min() > 0
        assert np.max(abs(self.h-self.h.T)) < 1.e-7

    def branch(self, pair, added):
        """Recover temperatures by solving for heat flow in the six altered branches."""
        assert np.min(added) >= 0.
        d = paths(pair, self.nominal + added)
        mat = I + self.e @ d
        determinant = np.linalg.det(mat)
        assert determinant > 0
        impedance = self.U.T @ d @ np.linalg.inv(mat) @ self.U
        t = self.forcing @ impedance.T + self.air
        return t, impedance, float(determinant)

    def compare(self, pair, delta):
        """Use the project's apply() as the reference for each equal contact trial."""
        reference = original.apply(self.source, self.loads.nodes, tuple(pair), float(delta))
        t, h, det = self.branch(pair, delta)
        d = paths(pair, self.nominal+delta)
        g = self.unmodified + self.B @ np.linalg.inv(d) @ self.B.T
        pair_g = np.linalg.inv(d[:2,:2])
        unassigned = pair_g.sum(axis=1) - self.rad
        error = float(np.max(abs(reference - t)))
        reciprocity = float(np.max(abs(h - h.T)))
        residual = float(np.max(abs((reference-self.air) @ g.T - self.forcing)))
        eig = float(np.min(np.linalg.eigvalsh(h)))
        assert error < 1.e-7 and reciprocity < 1.e-7 and residual < 1.e-7
        assert min(unassigned) > 0. and eig > 0. and np.min(h) > 0.
        checks = dict(project_delta_K=error, response_reciprocity_K_W=reciprocity,
                      node_residual_W=residual, smallest_response_eigenvalue_K_W=eig,
                      remaining_air_W_K=unassigned.tolist(), branch_determinant=det)
        return reference, checks

    def witness(self, i, t, pair, added):
        """Check a single row with its own thermal flows. Keep heat transfer internal."""
        rise = t - self.air
        d = paths(pair, self.nominal+added)
        q = np.linalg.solve(d, self.B.T@rise)
        residual = self.unmodified@rise + self.B@q - self.forcing[i]
        assert max(abs(residual)) < 1.e-7
        assert abs(sum(self.B@q) - sum(q[:2])) < 1.e-10
        return dict(**self.loads.describe(i), temperatures_C=dict(zip(NAMES,t.tolist())),
                    path_W=dict(zip(NAMES,q.tolist())), residual_W=float(max(abs(residual))))


def peak(temperatures, mask):
    """Return one complete case. Do not combine heat from separate maxima."""
    use = np.flatnonzero(mask)
    hot = temperatures[use,2:]
    i,j = np.unravel_index(hot.argmax(), hot.shape)
    return int(use[i]), TABS[j], float(hot[i,j])
