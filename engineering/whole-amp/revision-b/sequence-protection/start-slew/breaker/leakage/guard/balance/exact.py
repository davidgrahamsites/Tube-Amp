"""Use linear controlled sources for the exact return currents in both floating references."""
import solve_dc as m
from solve_dc import lin,patch
def relation(d):
    for k in ('K','R'):
        name=f'B_{k} {k} A I=-I(E_{k})'
        assert d.count(name)==1
        d=d.replace(name,f'F_{k} {k} A E_{k} -1')
    return d
def reform(args,opt,static=False):
    return relation(m.orig(args,opt,static) if opt in (3,4,5) else m.stable(args,opt,static))
def run(args,opt):
    with patch.object(lin,'build',reform):return lin.run(args,opt)

if __name__ == "__main__":
    import hot_grid
    hot_grid.run(run, "return", hot_grid.LIMITS, 4, (3,1,4,0,5,2), 8)
