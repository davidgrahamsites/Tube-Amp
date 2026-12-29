"""Test a timed precharge path before enabling the preamp heater converter."""
from concurrent.futures import ProcessPoolExecutor
import json

from check_heater_start_surge import AMP, surge


def trial(job):
    mains,ratio,phase,ohm,delay,stuck=job
    return surge((mains,ratio,phase,1.e-5),precharge=(ohm,delay,stuck))


if __name__ == '__main__':
    jobs=[(m,line,phase,ohms,delay,None) for m,line in ((120,1.1),(220,.9))
          for phase in (0,90,270) for ohms in (.68,1.5) for delay in (.1,.2)]
    jobs.extend((m,line,phase,.68,.50,None) for m,line in ((120,1.1),(220,.9)) for phase in (0,90,270))
    jobs.extend((m,line,90,.68,.2,fault) for m,line in ((120,1.1),(220,.9)) for fault in ('open','closed'))
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(trial,jobs))
    output=AMP/'simulation/heater-precharge.json'
    output.write_text(json.dumps(dict(checkpoint='CB-244',closed_switch_ohm=.003,rows=rows,
                                      hardware_verified=False),indent=1)+'\n')
