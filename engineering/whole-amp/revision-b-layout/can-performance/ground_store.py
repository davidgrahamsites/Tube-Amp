"""Use temporary disk-backed raster arrays. Leave the LoopViz copper and current equations unchanged."""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import contextmanager
from unittest.mock import patch
import numpy as np
import loopviz.solver.network as network


class RasterBacking:
    def __init__(self,folder):
        self.folder=folder
        self.n=0
        self.volume=0

    def __getattr__(self,key):
        return getattr(np,key)

    def full(self,shape,fill_value,dtype=None,*args,**kw):
        if not isinstance(shape,tuple) or len(shape)!=2 or np.prod(shape)<2_000_000 or args or kw or dtype is None:
            return np.full(shape,fill_value,dtype,*args,**kw)
        self.n+=1
        dst=self.folder/f"slice-{self.n}"
        raw=np.memmap(dst,mode="w+",dtype=dtype,shape=shape)
        self.volume+=raw.nbytes
        if fill_value!=0:
            raw[:]=fill_value
            raw.flush()
        return np.asarray(raw)

    def zeros(self,shape,dtype=float,*args,**kw):
        if args or kw:return np.zeros(shape,dtype,*args,**kw)
        return self.full(shape,0,dtype)


@contextmanager
def storage(cache):
    with TemporaryDirectory(dir=cache,prefix="ground-grid-") as root:
        holder=RasterBacking(Path(root))
        with patch.object(network,"np",holder):
            yield holder
        print("ground_store.py",holder.n,"rasters,",round(holder.volume/1048576),"MiB disk-backed",flush=True)
