"""CB-047. Exercise the same 680 pF receiver in small-signal AC analysis."""
from itertools import product
import json
import multiprocessing
import sys
from unittest.mock import patch
from charge_ready import gain,measure


class SweepFinished(Exception):
    """Stop the tone runner once the AC sweep is available."""


def run(job):
    sic,diode,isolation,cap,bleed,hot,local_scale,bias=job
    original=gain.audio
    result={}
    def ac(*args,**kw):
        row=original(*args,ac_only=True,cap_scale=local_scale,**kw)
        result.update(row['small_signal'])
        raise SweepFinished
    spec=(sic,diode,'audio',None,cap,bleed,('tone',.135,hot,bias,bias,None,0,False))
    try:
        with patch.object(gain,'audio',ac):
            measure(spec,top_ohm=40400,charger_pf=isolation)
    except SweepFinished:
        pass
    low,high=result['band_min_max_dB']
    endpoints=result['gain_dB']
    low=min(low,endpoints['20'],endpoints['20000'])
    high=max(high,endpoints['20'],endpoints['20000'])
    return dict(result,isolation_pF=isolation,terminal_pF=cap,bleed_kohm=bleed,
          hot_long_harness=hot,filter_cap_scale=local_scale,bias_V=bias,band_including_edges_dB=[low,high],
          passed=low>=-.5 and high<=.5)


if __name__=='__main__':
    jobs=product([sys.argv[1]],[sys.argv[2]],((.1,.1),(.1,20),(20,.1),(20,20)),
                 (680*552.7/560,680*567.3/560),(4559,4841),(False,True),(.95,1.05),(2.040,2.160))
    with multiprocessing.get_context('spawn').Pool(2,maxtasksperchild=8) as pool:
        rows=pool.map(run,jobs,chunksize=1)
    (gain.MODULE/'results/loaded-audio-band.json').write_text(json.dumps(dict(rows=rows),indent=1,default=float)+'\n')
