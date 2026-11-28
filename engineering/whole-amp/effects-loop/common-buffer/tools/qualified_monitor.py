"""CB-089. Verify power-on TLV9022 threshold timing and common-mode pulse rejection."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
from output_thermal_budget import RESULTS
from precharge_comparator import run

if __name__=='__main__':
    model=Path(sys.argv[1]).resolve()
    digest=sha256(model.read_bytes()).hexdigest()
    assert digest=='1668b6f13d0422c0e6d2fc31ad398b0011c20369f4dce845096c083363b0128d'
    transitions=list(product([model],(4.75,5.25),(15,100),(.001,.1)))
    pulses=[((model,logic,100,edge),stray,drop,surge) for logic,edge,stray,drop,surge in product(
            (4.75,5.25),(.001,.1),((10,10),(10,100),(100,10)),(2.073,16.422),((340,440),(440,550)))]
    def switched(args):
        return run(args,chip='TLV9022')
    def stepped(job):
        args,stray,drop,surge=job
        return run(args,'TLV9022',stray,drop,surge)
    with ThreadPoolExecutor(max_workers=4) as pool:
        steps=list(pool.map(switched,transitions))
        common=list(pool.map(stepped,pulses))
    (RESULTS/'qualified-monitor.json').write_text(json.dumps(dict(model_sha256=digest,
                    transitions=steps,common_mode=common),indent=1)+'\n')
