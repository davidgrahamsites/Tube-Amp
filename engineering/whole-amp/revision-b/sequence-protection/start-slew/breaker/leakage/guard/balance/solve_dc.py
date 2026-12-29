"""Refine the initial solve and the warm time steps without changing the physical circuit."""
import settled as s,linear as lin
from unittest.mock import patch
orig=lin.build
def stable(args,opt,static=False):
    d=orig(args,opt,static)
    line=next(x for x in d.splitlines()if x.startswith('.options'))
    choose=['method=gear maxord=1 reltol=.0003 abstol=1n vntol=2u gmin=1e-10',
            'method=gear maxord=2 reltol=.0003 abstol=1n vntol=5u gmin=1e-9',
            'method=trap maxord=1 reltol=.0001 abstol=1n vntol=1u gmin=1e-10',
            'method=gear maxord=1 reltol=.0005 abstol=1n vntol=5u gmin=5e-10',
            'method=gear maxord=1 reltol=.0001 abstol=1n vntol=1u gmin=1e-11 trtol=2',
            'method=gear maxord=2 reltol=.00025 abstol=1n vntol=1u gmin=1e-10 trtol=12']
    return d.replace(line,'.options itl1=1000 itl4=250 '+choose[opt])
def run(args,opt):
    with patch.object(lin,'build',stable):return lin.run(args,opt)

if __name__ == "__main__":
    import hot_grid
    hot_grid.run(run, "dc", sorted(hot_grid.LIMITS), 4, range(6), 8)
