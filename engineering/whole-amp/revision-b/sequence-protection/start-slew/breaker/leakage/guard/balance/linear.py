"""Solve the conducting regulator branch. Certify the original limits at each time point."""
import settled as s
from settled import np,sp
from unittest.mock import patch
build=s.assemble
def linear(args,opt,static=False):
    d=build(args,opt,static)
    gain=1000*232/49122
    target=1.25*49122/232+.00005*48890
    assert 'RSET OUT ADJ 232.0' in d and 'RLOW ADJ 0 48890.0' in d
    hi='BREG REGIN OUT I=max(0,min(.2,min((V(REGIN,OUT)-3)/1,(1.25-V(OUT,ADJ))*1000)))'
    lo='BIPROG REGIN ADJ I=5e-05*max(0,min(1,V(REGIN,OUT)/3))'
    assert d.count(hi)==1 and d.count(lo)==1
    return d.replace(hi,f'Vtarget tgt 0 {target}\nGreg REGIN OUT tgt out {gain}').replace(lo,'Iadj REGIN ADJ 50u')
def run(args,opt):
    cmd=sp.cmd
    more={}
    def capture(c):
        if c=='destroy all':
            try:
                def x(k):return np.array(sp.vector('v('+k+')'))
                goal=1.25*49122/232+.00005*48890
                ref=1000*(1.25-x('out')+x('adj'))
                amp=(goal-x('out'))*1000*232/49122
                more.update(min_A=min(amp),max_A=max(amp),error_A=max(abs(amp-ref)),
                    margin_A=min(x('regin')-x('out')-3-amp))
            except Exception:pass
        return cmd(c)
    with patch.object(s,'assemble',linear),patch.object(sp,'cmd',capture):
        row=s.simulate(args,opt)
    assert more and more['min_A']>0 and more['max_A']<.2 and more['margin_A']>0 and more['error_A']<1e-7,more
    return dict(row,**more)

if __name__ == "__main__":
    import hot_grid
    hot_grid.run(run, "linear", range(44), 3, (3,4,5,2,0,1), 9)
