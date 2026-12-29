"""Reuse a complete mesh solve only if its solver, geometry and energy checks match."""
from pathlib import Path
import argparse,fcntl,tempfile
from solve_plane import HERE,FILES,run
if __name__=='__main__':
    assert __debug__
    p=argparse.ArgumentParser()
    p.add_argument('board',choices=FILES)
    p.add_argument('mm',type=float,choices=(.10,.15))
    mode=p.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--rebuild',action='store_true')
    args=p.parse_args()
    tag=args.board
    mm=args.mm
    key=f'{tag}-{round(mm*1000)}'
    with (Path(tempfile.gettempdir())/f'renegade-bias-{key}.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        present=(HERE/'evidence'/(key+'.json')).exists()
        run(tag,mm,args.check or (present and not args.rebuild))
        print('bias_plane.py verified',key,flush=True)
