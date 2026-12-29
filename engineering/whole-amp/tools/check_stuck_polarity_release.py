"""Check contact opening after a stuck sign detector on a 20 ms warm outage."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json

from check_bypass_short_outage import SIM, replay
from check_main_loss_latch import observe
from check_screen_start_clamp import SHA, read_model


def run(job,model,loads,window,contact):
    nominal,phase=job
    case=(nominal,phase,.020,'playing_load',loads,'held',model)
    def monitor(t,v):
        return {mode:observe(window,t,v,mode if mode!='working' else None)['late']['first_clear_s']
                for mode in ('working','positive_on','negative_on')}
    held=replay(case,heater_probe=monitor)
    alarms=held['heater_detection']
    results={}
    for mode,clear in alarms.items():
        assert clear is not None
        opening=clear+contact
        both=replay(case,release_delays=(opening,opening))
        results[mode]=dict(clear_s=clear,both_contacts_open_after_loss_s=opening,
                           winding_one_cycle_A=both['winding_one_cycle_A'],
                           final_contact_return_peak_A=both['final_contact_return_peak_A'])
    return dict(nominal_V=nominal,phase_deg=phase,held_Arms=held['winding_one_cycle_A'],results=results)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('model')
    model=read_model(p.parse_args().model)
    loads=json.loads((SIM/'ht-warm-restart.json').read_text())['profiles_ohm']['playing_load']
    window=json.loads((SIM/'heater-loss-window.json').read_text())
    previous=json.loads((SIM/'main-loss-latch.json').read_text())
    contact=previous['coil_decay_s']+previous['contact_allocation_s']
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(partial(run,model=model,loads=loads,window=window,contact=contact),
                           product((120,220),range(0,360,30))))
    (SIM/'stuck-polarity-release.json').write_text(json.dumps(dict(checkpoint='CB-288',rows=rows,
        late_coil_and_contact_s=contact,model_sha256=SHA,hardware_verified=False,
        scope='Held-command comparison versus simultaneous late contact opening, high line, warm playing load and 20 ms main-only loss.'),indent=1)+'\n')
