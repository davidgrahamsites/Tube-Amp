"""Drive all three matched S3 loads from the same hot, low-line guitar input."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from check_hammond_feedback_windings import with_winding
from check_hot_rated_protection import SIM, baseline, candidate, driven_deck, replay_winding
from check_loaded_return_mix import change
from check_protected_mains_output import assess
from check_winding_sensor_margin import capture


def run(job):
    models,xml,original,anchor,winding,reference_winding,calibration = job
    tap = winding['tap']
    def test(base,end,copper,*_):
        common = driven_deck(candidate(base,reference_winding),anchor['input_mVpk'])
        assert sha256(common.encode()).hexdigest()==anchor['deck_sha256']
        selected = with_winding(common,winding,copper)
        circuit = change(selected,f'RLOAD SPEAKER 0 {tap}',
                         f'Vload_sense SPEAKER load_in 0\nRLOAD load_in 0 {tap}')
        assert circuit.splitlines().count('R31 OT_4 NFB_NODE 100000.0')==1
        params = dict(original['params'],drive_mVpk=anchor['input_mVpk'])
        trace = capture(circuit,end,params,speaker_check=True,measured_output_tap=tap)
        digest = sha256(circuit.encode()).hexdigest()
        evaluated, = assess([dict(params=params,trace=trace,deck_sha256=digest)],calibration)
        if tap==8:
            assert abs(evaluated['power_W']-anchor['power_W'])<=.025
            assert abs(evaluated['distortion_pct']-anchor['distortion_pct'])<=.025
            assert abs(evaluated['slow_margin_A']-anchor['slow_margin_A'])<=.0001
        return dict(tap_ohm=tap,winding_cap_pF=winding['cap_pF'],winding_leakage_H=winding['leak_H'],
                    deck_sha256=digest,speaker=trace['speaker'],slow_margin_A=evaluated['slow_margin_A'],
                    fast_margin_A=evaluated['fast_margin_A'],permitted_by_winding_monitor=evaluated['rated_permitted'],
                    winding_sensor_cases=trace['results'])
    return replay_winding(original,'hot_copper',models,xml,test)['trace']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for n in ('sic','us1g','bav','us1m'):
        parser.add_argument(n)
    models = tuple(vars(parser.parse_args()).values())
    paths = [SIM/n for n in ('hot-rated-protection.json','candidate-feedback.json','preamp-winding-restart.json','winding-calibration.json')]
    rated, feedback, originals, calibration = [json.loads(p.read_text()) for p in paths]
    anchor, = [r['assessment'] for r in rated['rows'] if r['mains_V']==198]
    original, = [r for r in originals['rows'] if r['mains_V']==198 and r['params']['preload_ohm']==96900]
    capacitance = {4:125,8:75,16:75}
    options = [r for r in feedback['families'] if r['accepted'] and round(r['cap_pF'])==capacitance[r['tap']]]
    assert sorted(r['tap'] for r in options)==[4,8,16] and rated['complete']
    with TemporaryDirectory() as tmp:
        xml = str(Path(tmp)/'main.xml')
        subprocess.run([baseline.amp.loop.CLI,'sch','export','netlist','--format','kicadxml',
                        '-o',xml,str(baseline.amp.BOARD)],check=True)
        jobs = [(models,xml,original,anchor,w,rated['winding'],calibration) for w in options]
        with ProcessPoolExecutor(max_workers=2) as pool:
            rows = list(pool.map(run,jobs))
    record = dict(checkpoint='CB-371',hardware_verified=False,mains_V=198,frequency_Hz=1000,
                  input_mVpk=anchor['input_mVpk'],trim_ohm=21000,rows=rows,
                  source_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},
                  scope='Same input at every position, 4/8/16 Ω matched resistors and R31 on 4 Ω. '
                        'Only the 8 Ω position carries the 25 W requirement. Tap-specific small-signal fits, '
                        'linear core and assumed hot copper. Actual transformer polarity and temperature are unmeasured.')
    (SIM/'powered-output-selector.json').write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
