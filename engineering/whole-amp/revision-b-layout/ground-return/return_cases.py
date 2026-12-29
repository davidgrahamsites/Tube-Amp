"""Compare matched endpoints first. A short pilot never advances the full-run counter past saved cases."""
import gc
from return_circuit import Layout,runner,Path,sys


def run(root,layout,key,check,quick):
    if not quick:
        runner.run(root,key,check,False,layout)
        return
    assert key in runner.ref.MODES
    mode,value=key.split(':')
    h=float(value)
    code=runner.stamp(layout)
    cases=[(t,s) for t,s in runner.prior.jobs(mode,h)
           if t in ('102-drive-64','325-drive-64','325','453-drive-64')and s=='nominal']
    assert cases,cases
    if check:
        for tag,state in cases:runner.solve(root,mode,h,tag,state,code,layout=layout)
    else:
        with layout.circuit(root,h,mode)as pair:
            for tag,state in cases:runner.solve(root,mode,h,tag,state,code,pair,layout=layout)
    assert code==runner.stamp(layout)


if __name__=='__main__':
    assert __debug__
    base=Path(sys.argv[1])
    trial=Layout(base,sys.argv[2])
    for key in sys.argv[3:]:
        if key.startswith('--'):continue
        run(base/'board',trial,key,'--check'in sys.argv,'--pilot'in sys.argv)
        gc.collect()
