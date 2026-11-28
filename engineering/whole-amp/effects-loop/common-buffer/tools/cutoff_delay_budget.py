"""CB-081. Compare independent cutoff delay, surviving storage and the original startup windows."""
from itertools import product
import json
import math
from unittest.mock import patch

from local_reservoir import FILM, thresholds
from low_line_cutoff import closed_form
import low_line_rail as rail
from output_thermal_budget import RESULTS


if __name__ == '__main__':
    trip = thresholds()[1]
    limit, resistance = 350., 855.
    faults, starts = [], []
    for count in range(2,7):
        minimum = (count-1)*FILM*.95**2
        maximum = count*FILM*1.05**2
        for raw, delay_ms in product((440,550),(2,10)):
            log_ratio = math.log((raw-trip)/(raw-limit))
            peak = closed_form(raw,resistance,minimum*1e-6,delay_ms/1000,start=trip)
            faults.append(dict(count=count,one_open_min_uF=minimum,raw_V=raw,delay_ms=delay_ms,
                               cutoff_at_V=trip,pin_peak_V=peak,below_limit=peak<limit,
                               latest_interrupt_ms=1000*resistance*minimum*1e-6*log_ratio,
                               minimum_for_delay_uF=delay_ms*1000/(resistance*log_ratio),
                               max_storage_J=.5*maximum*1e-6*limit**2))
        # The four original electrolytic leakages are retained as in CB-011.
        with patch.object(rail,'CAP_NOM',maximum/(4*1.2)), \
             patch.object(rail,'VBE_ONSET_HOT',.02673*rail.CAND['sense']*1.01):
            for raw in (340,390,440):
                starts.append(dict(rail.startup(rail.CAND,raw-5.),count=count,applied_raw_V=raw))
    (RESULTS/'cutoff-delay-budget.json').write_text(json.dumps(dict(resistance_ohm=resistance,
            absolute_max_V=limit,faults=faults,starts=starts),indent=1)+'\n')
