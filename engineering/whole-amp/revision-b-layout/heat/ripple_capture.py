"""Read C29 and C30 from a fixed batch already running on this machine. Leave the solver files alone."""
from pathlib import Path
import select
from contextlib import closing
import sys
import zipfile
import os
import time
import numpy as np


def output(raw,probe):
    tgt=probe/(raw.stem+'.npz')
    with raw.open('rb') as f:
        # Keep a read descriptor even if the solver unlinks its own file after conversion.
        for _ in range(120):
            try:
                f.seek(0)
                with np.load(f) as data:
                    time_s=data['t']
                    y=data['@c29[i]']
                    z=data['@c30[i]']
                assert len(y)==len(time_s)==len(z) and max(abs(y-z))<1.e-7
                np.savez_compressed(tgt,t=time_s,y=y,z=z)
                print('ripple_capture.py',tgt.name,len(y),flush=True)
                return
            except (zipfile.BadZipFile,EOFError,ValueError):
                time.sleep(.25)
    raise RuntimeError(raw)


def read_batch(folder,requested):
    probe=folder/'board'/'ripple'
    probe.mkdir(exist_ok=True)
    # This reader exits with the fixed batch. Capture only the listed waveforms.
    wanted={f'heat-raw-{r}.npz' for r in requested}
    assert wanted and all('/' not in name for name in wanted)
    fd=os.open(folder,os.O_RDONLY)
    try:
        start=time.monotonic()
        with closing(select.kqueue()) as queue:
            change=select.kevent(fd,filter=select.KQ_FILTER_VNODE,flags=select.KQ_EV_ADD|select.KQ_EV_CLEAR,
                                 fflags=select.KQ_NOTE_WRITE|select.KQ_NOTE_EXTEND)
            queue.control([change],0,0.)
            print('ripple_capture.py',sorted(wanted),flush=True)
            while wanted:
                wanted={k for k in wanted if not (probe/k).is_file()}
                for name in sorted(wanted):
                    if (folder/name).is_file():
                        output(folder/name,probe)
                        wanted.remove(name)
                if not wanted:break
                remain=9*3600-(time.monotonic()-start)
                if remain<0:raise TimeoutError(sorted(wanted))
                queue.control([],1,remain)
    finally:
        os.close(fd)


if __name__=='__main__':read_batch(Path(sys.argv[1]),sys.argv[2:])
