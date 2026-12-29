"""Two thermal paths to a common fixed temperature, with no credit for the leads."""
import numpy as np


def matrix(pair):
    a,b,m=pair
    assert min(a,b)>m>=0
    return np.array([[a,m],[m,b]])


def terms(matrix):
    return np.array([matrix[0,0],matrix[1,1],matrix[0,1]])


class Paths:
    def __init__(self,source,wall,fins,tab):
        self.s=source
        self.tab=tab
        self.w=np.linalg.inv(matrix(wall))
        self.f=np.linalg.inv(matrix(fins))
        # For G=w+x*f each entry of inverse(G) is a linear numerator
        # over the quadratic determinant. Verify a falling response for x>=0.
        n0=matrix(wall)*np.linalg.det(self.w)
        n1=matrix(fins)*np.linalg.det(self.f)
        c0=np.linalg.det(self.w)
        c2=np.linalg.det(self.f)
        c1=np.linalg.det(self.w+self.f)-c0-c2
        assert min(c0,c1,c2)>0 and np.all(n1*c0<n0*c1)

    def response(self,eta):
        r=np.linalg.inv(self.w+eta*self.f)
        assert np.max(abs(r-r.T))<1.e-10
        return terms(r)

    def threshold(self,aim=None):
        def clears(x):
            p=self.response(x)
            if aim is None:return self.s.tabs(p,self.tab).max()<=self.s.board.goal
            return np.all(p<=self.s.targets[aim])
        if clears(0.):return 0.
        if not clears(1.):return None
        a,b=0.,1.
        for _ in range(40):
            mid=(a+b)/2
            if clears(mid):b=mid
            else:a=mid
        return b

    def point(self,eta):
        pair=self.response(eta)
        tj=self.s.tabs(pair,self.tab)
        taps=self.s.summarize(tj)
        i=taps['120']['index']
        rise=self.s.groups@matrix(pair)
        wall=rise@self.w
        air=rise@(eta*self.f)
        residual=abs(wall+air-self.s.groups).max()
        assert residual<1.e-9 and np.all(rise>0)
        air_fraction=matrix(pair)@self.f.sum(axis=1)*eta
        assert np.all(air_fraction>=0)and np.all(air_fraction<1)
        limit=None
        if eta>0:
            delta=(self.s.board.goal-tj)/air_fraction[[0,1,1,1]]
            limit=float(self.s.board.air+delta.min())
        return dict(eta=eta,pair_K_W=pair.tolist(),taps=taps,
            primary=bool(np.all(pair<=self.s.targets['primary'])),
            lower_coupling=bool(np.all(pair<=self.s.targets['lower_coupling'])),
            balance_W=float(residual),base_rise_K=rise[i].tolist(),
            fin_W=air[i].tolist(),tray_W=wall[i].tolist(),air_gain=air_fraction.tolist(),
            fin_only_air_limit_C=limit,both_air_limit_C=float(self.s.board.air+self.s.board.goal-tj.max()))
