"""Keep the same warm 1 kHz drive as the guard trial. Change the speaker and its cable only."""
from pathlib import Path
from unittest.mock import patch
import sys
import json
from hashlib import sha256
import guard_rating as g
from guard_rating import p,c,off
import speaker_power as meter
import cajun_direct as speaker
import cajun_travel as travel

E=g.E
MODEL='p30000'
SOURCE=E/'cajun-loads.json'
DATA=json.loads(SOURCE.read_text())
LEVEL=speaker.MODELS[MODEL]
NODES=('moving','meter_motion')+tuple('coil_'+str(j) for j in range(5))
FILES=[Path(__file__),Path(meter.__file__),Path(speaker.__file__),Path(travel.__file__),Path(g.__file__),SOURCE]
HASHES={f.name:sha256(f.read_bytes()).hexdigest() for f in FILES}
STAMP=sha256(json.dumps(HASHES,sort_keys=True).encode()).hexdigest()
NAME='driver30'


def fixture(folder,line,key):
    d=g.guarded(folder,line,key)
    assert d.count('RLOAD SPEAKER 0 8.0')==1 and d.count('CCABLE INPUT 0 470p')==1
    assert LEVEL==next(q for q in DATA['models'] if q['name']==MODEL)
    d=speaker.speaker(d.replace('RLOAD SPEAKER 0 8.0','RLOAD SPEAKER 0 8'),LEVEL,2.)
    assert d.count('Rvoice SPEAKER coil_4 7.01\n')==1
    assert d.count('Lmotion moving 0 ')==1 and d.count('Ccable speaker 0 2.0n')==1
    d=d.replace('Ccable speaker 0 2.0n','Coutputlead speaker 0 2.0n')
    d=d.replace('Lmotion moving 0 ','Lmotion moving x_motion ')
    assert d.count('\n.end\n')==1
    # The 1 ohm transfer factor gives one volt per ampere without adding series loss.
    return d.replace('\n.end\n',f'\nVrc_motion_meter x_motion 0 0\nHrc_motion_gain meter_motion 0 Vrc_motion_meter 1\n* reactive {STAMP}\n.end\n')


def measure(t,w,end,hz):
    result=g.measure(t,w,end,hz)
    result['transducer']=meter.windows(t,w,end,LEVEL,DATA['driver'],travel.BL)
    return result


def run(folder,line,counts):
    origin=E/f'combined-{g.KEY}-{line}.json'
    old=json.loads(origin.read_text())
    assert old['checks']['audio_and_winding_only'] and not old['release']
    drive=old['drive_mVpk']
    seed=old['runs'][-1]['initial_slow_nodes_V']
    assert old['runs'][-1]['input_mVpk']==drive
    assert not set(seed).intersection(NODES)
    add=tuple(n for n in g.model.NODES+g.NAMES+NODES if n not in p.LATE+p.rated.NODES)
    trials=[]
    with patch.dict(c.OPTIONS,{NAME:g.model.VERSIONS['C']}),patch.object(c,'NET',g.model.trial_input),\
         patch.object(p,'net',fixture),patch.object(p,'capture',measure),\
         patch.object(p,'LATE',p.LATE+add),patch.object(p.rated,'run_transient',off.checked):
        d=fixture(folder,line,NAME)
        if not counts:
            print('fixture',line,drive,p.fixture_hash(d),flush=True)
            return
        for n in counts:
            # The shared adapter computes a legacy V^2/8 column internally. Drop it from all speaker output.
            record=p.analyze(folder,line,drive,seed,n,loop=NAME)
            q=record['steady_winding_sensor']
            a,b=q['transducer']
            assert abs(q['stress'][-1]['speaker']['rms']-b['voltage_Vrms'])<1.e-8
            trials.append(dict(input_mVpk=drive,steps_per_cycle=n,applied_deck_sha256=record['applied_deck_sha256'],
                duration_s=record['duration_s'],steady=q,bank_and_pass=record['last_four_100ms'][-1]['bank_and_pass'],
                winding_rms_A=record['last_four_100ms'][-1]['winding_rms_A']))
            print('real power',n,b['real_W'],b['fundamental_W'],b['relative_Z_error'],b['residual_W'],flush=True)
    if counts!=[128,256]:return
    assert len({x['applied_deck_sha256'] for x in trials})==1
    last=[x['steady']['transducer'][-1] for x in trials]
    rows=[r for t in trials for r in t['steady']['transducer']]
    check=dict(power_change_W=abs(last[1]['real_W']-last[0]['real_W']),
        energy_residual_W=max(abs(r['residual_W']) for r in rows),
        relative_impedance_error=max(r['relative_Z_error'] for r in rows),
        output_drift_W=max(abs(t['steady']['transducer'][1]['real_W']-t['steady']['transducer'][0]['real_W']) for t in trials))
    result=dict(line_V=line,hardware_verified=False,release=False,hashes={**HASHES,origin.name:sha256(origin.read_bytes()).hexdigest()},
        previous=old['checks'],drive_mVpk=drive,seed=seed,trials=trials,checks=check,
        scope='Same initial slow nodes and input level as the matched 8 ohm guard run. Use the fitted Ragin Cajun small-signal impedance at high drive as a sensitivity calculation only. Measure terminal current beyond 2 nF of lead capacitance. Include the fitted loss branches and magnetic energy. No magnetic compression, heated coil, acoustic or cone validation.')
    (E/f'loaded-guard-{line}.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    run(Path(sys.argv[1]),int(sys.argv[2]),list(map(int,sys.argv[3:])))
