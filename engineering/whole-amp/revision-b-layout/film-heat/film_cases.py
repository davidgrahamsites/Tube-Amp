"""Use the same 107 loads on the isolated film bank trial."""
import gc,sys
from pathlib import Path
import film_circuit as drawing
from film_circuit import runner


if __name__=='__main__':
    assert __debug__
    root=Path(sys.argv[1])/'board'
    for key in sys.argv[2:]:
        if key.startswith('--'):continue
        runner.run(root,key,'--check'in sys.argv,'--sample'in sys.argv,drawing)
        gc.collect()
