"""Compare the mixer limiter with the full dry and spring small-signal paths."""
from pathlib import Path
from unittest.mock import patch
import argparse
import json
import math

from check_mixer_limiter import amp,network,DIVIDERS,BAV199_SHA,vendor_model
import check_return_mix_transfer as transfer


def measure(sic,diode,bav):
    original=transfer.netlist
    model=vendor_model(Path(bav),BAV199_SHA,'DI_BAV199')
    rows=[]
    for state,source in [('active','pedal'),('active','tank'),('muted','pedal')]:
        control=transfer.sweep(sic,diode,state,source)
        for label,(upper,lower) in DIVIDERS.items():
            def attach(*args):
                return network(original(*args),model,upper,lower)
            with patch.object(transfer,'netlist',attach):
                trial=transfer.sweep(sic,diode,state,source)
            for baseline,changed in zip(control,trial,strict=True):
                assert baseline['hz']==changed['hz']
                results={}
                for key in ('mix_out','speaker'):
                    a=complex(*baseline['responses'][key])
                    b=complex(*changed['responses'][key])
                    results[key]=20*math.log10(abs(b/a))
                rows.append(dict(state=state,source=source,divider=label,hz=changed['hz'],
                                 change_dB=results,baseline=baseline['responses'],trial=changed['responses']))
    return rows


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','diode','bav'):
        parser.add_argument(name)
    args=parser.parse_args()
    output=dict(checkpoint='CB-226',rows=measure(args.sic,args.diode,args.bav),hardware_validated=False)
    (amp.AMP/'simulation/limiter-transfer.json').write_text(json.dumps(output,indent=1)+'\n')
