"""Compare compensation at identical tap, Presence and speaker/cable conditions."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from check_hammond_feedback_windings import SIM

PROFILES = [
    ('PI 68',68,0,None), ('PI 100',100,0,None), ('4-ohm tap RC',47,0,(8.2,220e-9)),
    ('PI 68 lead 22',68,22,None), ('PI 68 light damping',68,0,(4.7,2.2e-6)),
    ('PI 68 heavy damping',68,0,(4.7,6.8e-6)), ('PI 100 lead 12',100,12,None),
    ('PI 120 lead 18',120,18,None), ('PI 100 lead 22',100,22,None),
    *((f'PI {pi} lead {fb}',pi,fb,None) for pi in (95,105) for fb in (9.4,14.6)),
]


def key(row):
    return row['tap'],row['cap_pF'],row['presence'],row['load']


def compact(rows,original):
    matched={key(r):r for r in original}
    assert len(rows)==len(matched) and {key(r) for r in rows}==set(matched)
    def limits(subset):
        gms=[r for r in subset if r['min_gain_margin_dB'] is not None]
        angles=[r for r in subset if r['min_unity_angle_deg'] is not None]
        return dict(count=len(subset),pass_all=sum(r['passes_screen'] for r in subset),
                    min_gain_margin_dB=min(r['min_gain_margin_dB'] for r in gms) if gms else None,
                    min_unity_angle_deg=min(r['min_unity_angle_deg'] for r in angles) if angles else None,
                    max_peak_dB=max(r['peak_dB_1k_to_100k'] for r in subset))
    bands={}
    for hz in ('5000','10000','20000'):
        delta={key(r):r['response_dB_vs_1k'][hz]-matched[key(r)]['response_dB_vs_1k'][hz] for r in rows}
        largest=max(delta,key=lambda k:abs(delta[k]))
        bands[hz]=dict(min_dB=min(delta.values()),max_dB=max(delta.values()),worst_case=largest)
    return dict(overall=limits(rows),by_load={name:limits([r for r in rows if r['load']==name])
                for name in sorted({r['load'] for r in rows})},audio_change_vs_original=bands,
                max_probe_DC_shift_V=max(r['max_probe_DC_shift_V'] for r in rows),
                independent_Y_check=max(r['Y_matrix_relative_error'] for r in rows if 'Y_matrix_relative_error' in r),
                cases=[[*key(r),r['min_gain_margin_dB'],r['min_unity_angle_deg'],r['peak_dB_1k_to_100k'],r['peak_Hz']] for r in rows])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('sic','us1g','bav','us1m'):
        parser.add_argument(name)
    models=list(vars(parser.parse_args()).values())
    base=SIM/'candidate-feedback.json'
    original=json.loads(base.read_text())['rows']
    with TemporaryDirectory() as tmp:
        def profile(spec):
            name,pi,fb,rc=spec
            output=Path(tmp)/(name+'.json')
            command=[sys.executable,str(Path(__file__).with_name('check_candidate_feedback.py')),*models,
                     '--pi-pf',str(pi),'--feedback-pf',str(fb),'--output',str(output)]
            if rc:
                command+=['--snubber',*(str(v) for v in rc)]
            subprocess.run(command,check=True)
            rows=json.loads(output.read_text())['rows']
            return dict(label=name,pi_pF=pi,feedback_pF=fb,damping_at_4ohm_RC=rc,**compact(rows,original))
        with ThreadPoolExecutor(max_workers=2) as pool:
            trials=list(pool.map(profile,PROFILES))
    result=dict(checkpoint='CB-365',hardware_verified=False,native_circuit_changed=False,
                baseline_sha256=sha256(base.read_bytes()).hexdigest(),baseline=compact(original,original),profiles=trials,
                case_columns=['tap_ohm','winding_cap_pF','presence','load','min_gain_margin_dB','min_unity_angle_deg',
                              'peak_dB_1k_to_100k','peak_Hz'])
    (SIM/'candidate-feedback-comparison.json').write_text(json.dumps(result,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':
    main()
