"""Compare the 100 VA auxiliary transformer with the remote bank under wider wiring budgets."""
from concurrent.futures import ProcessPoolExecutor
import json
from unittest.mock import patch

import guard_transformer
from reservoir_delivery import RESULTS, rectifier_jobs, test_case


def screen(args):
    part = guard_transformer.TRANSFORMERS[1]
    assert part['mpn'] == 'VPT30-3330'
    with patch.object(guard_transformer,'TRANSFORMERS',[part]):
        return test_case(args)


def main():
    jobs = rectifier_jobs()
    configurations = [('Nichicon',.010,.015,None,None),
                      ('KEMET room',.010,.015,.012,.006),
                      ('KEMET stress',.010,.015,.18,.018)]
    cases = []
    with ProcessPoolExecutor(max_workers=3) as pool:
        for trial in configurations:
            rows = list(pool.map(screen,[(job,trial) for job in jobs]))
            assert len(rows)==36
            mins = {key:min(r[key] for r in rows) for key in ('board_positive_min_V','board_negative_min_V','U4_min_V')}
            maxs = {key:max(r[key] for r in rows) for key in ('board_positive_max_V','board_negative_max_V','winding_rms_A','bank_ripple_rms_A')}
            thermal = {ref:max(r['junction_upper_C'][ref] for r in rows) for ref in rows[0]['junction_upper_C']}
            passed = (mins['board_positive_min_V']>=16 and mins['board_negative_min_V']>=17.5 and mins['U4_min_V']>=13
                      and maxs['board_positive_max_V']<=27 and maxs['board_negative_max_V']<=30
                      and maxs['winding_rms_A']<=3.33 and max(thermal.values())<=97)
            print(trial[0],mins,maxs,thermal,passed,flush=True)
            cases.append(dict(bank=trial[0],charging_ohm_each=trial[1],delivery_ohm_each=trial[2],minima=mins,
                              maxima=maxs,junction_upper_C=thermal,sampled_voltage_winding_cooling_pass=bool(passed),rows=rows))
    path = RESULTS/'reservoir-transformer.json'
    path.write_text(json.dumps(dict(checkpoint='CB-140',transformer=guard_transformer.TRANSFORMERS[1],
                    basis='Two coupled supply half-windings represented by equal anti-phase sources and series resistances derived from assumed regulation. CB-135 improved sink targets and 70 C inlet. No core-saturation model or installed measurements.',scenarios=cases),indent=2)+'\n')


if __name__=='__main__':
    main()
