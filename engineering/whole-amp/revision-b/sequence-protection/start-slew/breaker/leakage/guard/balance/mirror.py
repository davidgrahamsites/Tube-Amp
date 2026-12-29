"""Exchange the input and output of each unity voltage and current port pair."""
import exact as e
from exact import lin,patch
def mirror(d,keys):
    for k in keys:
        line=f'E_{k} {k}C 0 {k} A 1'
        sense=f'F_{k} {k} A E_{k} -1'
        assert line in d and sense in d
        d=d.replace(line,f'E_{k} {k} A {k}C 0 1').replace(sense,f'F_{k} {k}C 0 E_{k} -1')
    return d
def reform(args,opt,static=False):
    return mirror(e.reform(args,opt,static),['KR','KR','R','K','KR','K'][opt])
def run(args,opt):
    with patch.object(lin,'build',reform):return lin.run(args,opt)

if __name__ == "__main__":
    import hot_grid
    hot_grid.run(run, "mirror", [2,8,14,20,26,1,3,7,19,28], 5, (1,0,4,3,5,2), 8)
