"""Compare one fixed input on the fitted speaker. Preserve the higher-drive failure."""
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json
import sys

import loaded_guard as driver
from loaded_guard import p,c,g,off
from speaker_cases import choose

INPUT=9.0
NAME='driver30'
E=driver.E


def run(folder,line):
    reference=E/f'combined-{g.KEY}-{line}.json'
    source=json.loads(reference.read_text())
    assert source['checks']['audio_and_winding_only'] and source['drive_mVpk']>INPUT
    seed=source['runs'][-1]['initial_slow_nodes_V']
    add=tuple(n for n in g.model.NODES+g.NAMES+driver.NODES if n not in p.LATE+p.rated.NODES)
    assert len(add)==len(set(add)) and not set(seed).intersection(driver.NODES)
    trials=[]
    with patch.dict(c.OPTIONS,{NAME:g.model.VERSIONS['C']}),patch.object(c,'NET',g.model.trial_input),\
         patch.object(p,'net',driver.fixture),patch.object(p,'capture',driver.measure),\
         patch.object(p,'LATE',p.LATE+add),patch.object(p.rated,'run_transient',off.checked):
        for n in (128,256):
            r=p.analyze(folder,line,INPUT,seed,n,loop=NAME)
            last=r['last_four_100ms'][-1]
            z=r['steady_winding_sensor']
            assert r['duration_s']==.9 and r['input_mVpk']==INPUT and z['cutoff']['last']>=.9-1.e-9
            a,b=z['transducer']
            assert abs(b['voltage_THD_pct']-last['distortion_pct'])<.02
            trials.append(dict(input_mVpk=INPUT,steps_per_cycle=n,applied_deck_sha256=r['applied_deck_sha256'],
                duration_s=r['duration_s'],steady=z,bank_and_pass=last['bank_and_pass'],winding_rms_A=last['winding_rms_A']))
            print('speaker_level.py | 9 mV',line,n,b['real_W'],b['voltage_THD_pct'],flush=True)
    assert len({t['applied_deck_sha256'] for t in trials})==1
    records=[r for t in trials for r in t['steady']['transducer']]
    check=dict(power_change_W=abs(records[1]['real_W']-records[3]['real_W']),
        energy_residual_W=max(abs(r['residual_W']) for r in records),
        relative_impedance_error=max(r['relative_Z_error'] for r in records),
        output_drift_W=max(abs(t['steady']['transducer'][1]['real_W']-t['steady']['transducer'][0]['real_W']) for t in trials))
    hashes={**driver.HASHES,**{q.name:sha256(q.read_bytes()).hexdigest() for q in [reference,Path(__file__)]}}
    result=dict(line_V=line,hardware_verified=False,release=False,hashes=hashes,
         previous=source['checks'],drive_mVpk=INPUT,seed=seed,trials=trials,checks=check,
         scope='Test 9 mV peak as a fixed 1 kHz comparison. Keep the original guard seed, speaker model and cable. Compare total real power, current and terminal distortion independently of the 8 ohm rating. No loudspeaker or amplifier rating follows from this model.')
    (E/f'level-guard-{line}.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]),choose(sys.argv[2]))
