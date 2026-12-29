"""Recompute this study. Write only the local receipt on explicit request."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import envelope as e
import replay


def result():
    b = e.channels()
    s = e.sag(b)
    source = [e.ROOT/name for name in ('check.py','envelope.py','replay.py')]
    source += [e.SIM/name for name in ('preamp-cut-driver.json','preamp-run-permit.json','preamp-mains-clear.json')]
    source += [e.TOOLS/name for name in ('check_preamp_run_permit.py','check_preamp_mains_clear.py',
                                       'spice_runtime.py','check_return_contact_drive.py')]
    archive = dict(cut_us=sum(e.OLD['timing_trial_s'].values())*1e6,
                   old_permit_us=e.PERMIT['maximum_loss_to_off_trial_s']*1e6,
                   control_us=e.CLEAR['five_volt_off_trial_s']*1e6)
    assert abs(archive['old_permit_us']-archive['cut_us']-100)<1e-8
    assert abs(archive['control_us']-archive['old_permit_us']-3)<1e-8
    return dict(scope='FB-496. Conditional calculation to the active-low clear pin. No current or hardware claim.',
                hardware_verified=False,archive=archive,thresholds=b,early=s,power=e.power(),
                control=e.control_pullup(),history=replay.recovery(),faults=replay.latch(b,s),spice=replay.spice(b,s),
                hashes={str(f.relative_to(e.WHOLE)):sha256(f.read_bytes()).hexdigest() for f in source})


def main():
    p = ArgumentParser()
    commands = p.add_mutually_exclusive_group(required=True)
    commands.add_argument('--save',action='store_true')
    commands.add_argument('--check',action='store_true')
    args=p.parse_args()
    f=e.ROOT/'evidence'/'supervisor.json'
    r=result()
    expected=json.dumps(r,indent=2,allow_nan=False)+'\n'
    if args.save:
        f.write_text(expected)
    else:
        assert f.read_text()==expected,'Unexpected input, solver or result drift.'
    b=r['thresholds']
    print('Saved' if args.save else 'Checked',sum(v['corners'] for v in b['rows']),'corners,',
          r['faults']['timed'],'timed latch checks,',sum(t['paths'] for t in r['spice']['trials']),'RC crossings')
    print('Four deep steps, earlier raw step, open line and interface limit (µs):',
          b['max_active_us'],r['early']['rows'][0]['max_step_from_old_max_us'],b['max_open_output_us'],b['integration_us'])


if __name__ == '__main__':
    main()
