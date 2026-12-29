"""Compare actual cathode trajectories with a common or isolated heater reference."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess
from unittest.mock import patch

import numpy as np
import check_coupled_main_supply as amp

PREAMP=('cl_k1','cl_k2','dr_k1','dr_k2','dr_k3','dr_cf','pi_k')
OUTPUT=('k_a','k_b')


def probe(job, *, transform=None, steps=144, stop=1.6):
    models,xml,name,index,line,level=job
    deck_job=[*models,xml,index,220,line,True,False,stop,steps,level,'372JX',16577.1484375,4700,True]
    try:
        original=amp.assembly
        def build(*args):
            deck=original(*args)
            return transform(deck) if transform else deck
        with patch.object(amp,'assembly',build):
            result=amp.solve(deck_job,extra_nodes=tuple(n for n in PREAMP if n!='dr_cf'))
    except (AssertionError,ValueError) as error:
        return dict(case=name,unresolved=str(error)[-900:])
    sp=amp.sp
    t=np.asarray(sp.vector('time'))
    ts=stop+(np.arange(25600)/256-100)*.001
    def volts(node):
        return np.interp(ts,t,sp.vector('v('+node+')'))
    half=abs(volts('heater'))/2
    rows={}
    base=volts('b_pre')
    for tube in (*PREAMP,*OUTPUT):
        vk=volts(tube)
        limit=180 if tube in PREAMP else 100
        rows[tube]=dict(low_reference_V=float(max(vk+half-limit)),
                        high_reference_V=float(min(vk-half+limit)),
                        native_max_hk_V=float(max(abs(vk-volts('href'))+half)),
                        grounded_ct_max_hk_V=float(max(abs(vk)+half)),
                        ideal_split_max_hk_V=float(max(abs(vk-(base/2 if tube in PREAMP else 0))+half)))
    sp.cmd('destroy all')
    windows = {period: {key: result[period][key] for key in
                        ('fundamental_W','thd_pct','b_main','b_screen','b_pre','b_early','bias_out')}
               for period in ('prior','final')}
    return dict(case=name,line=line,pickup_mV=level,steps=steps,end_s=stop,windows=windows,
                speaker_W=result['final']['fundamental_W'],thd_pct=result['final']['thd_pct'],channel=('dirty' if index==2 else 'clean'),
                heater_rms_V=result['final']['heater_Vrms'],b_pre_mean_V=float(base.mean()),nodes=rows,
                common_fixed_reference_V=[max(r['low_reference_V'] for r in rows.values()),
                                          min(r['high_reference_V'] for r in rows.values())])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic');parser.add_argument('diode')
    args=parser.parse_args()
    cases=[('low_clean_25W',1,.9,12.85),('high_idle',0,1.1,0),('high_clean_overload',1,1.1,200),
           ('nom_dirty_rated',2,1,.63),('high_dirty_20mV',2,1.1,20),('high_dirty_200mV',2,1.1,200)]
    with TemporaryDirectory() as tmp:
        xml=str(Path(tmp)/'main.xml')
        subprocess.run([amp.loop.CLI,'sch','export','netlist','--format','kicadxml','-o',xml,str(amp.BOARD)],check=True)
        with ProcessPoolExecutor(max_workers=2) as pool:
            rows=list(pool.map(probe,[((args.sic,args.diode),xml,*case) for case in cases]))
    output=dict(checkpoint='CB-229',winding='372JX heater',rows=rows,thermal_emission_modeled=False,
                ideal_split_includes_divider_loading=False,hardware_verified=False)
    (amp.AMP/'simulation/heater-reference-trajectories.json').write_text(json.dumps(output,indent=1)+'\n')
