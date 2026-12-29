"""Compile fixed solver records. Reject incomplete sweeps and mismatched current models."""
from pathlib import Path
import json
import csv
import sys
from hashlib import sha256
import numpy as np
from metrics import measure,limits,markers
from rated_signal import HERE,RAILS,GAIN,REFERENCE,RECORD,RATED,reduced
from schedule import CLEAN,DRIVE,LONG,STEPS
from refine import EXTRA
from capture import verified_deck,src

E=HERE/'evidence'
def read_case(folder,d,ch,mv,step,stop):
    model=src.p.parallel.hot.hot.driven_deck(reduced(d,ch),mv)
    fixture=src.p.fixture_hash(model)
    name=f'{ch}-{mv:g}-{step}-{stop:g}-{fixture[:10]}.npz'
    with np.load(folder/name) as raw:
        w={k:raw[k] for k in raw.files}
    assert fixture==str(w['fixture'])
    return measure(w['t'],w,step,stop,mv,ch)

def compile_cases(folder):
    d=verified_deck(folder)
    import subprocess
    sp=src.p.rated.sp
    sp.cmd('version')
    tool=next(l.strip() for l in reversed(sp.logs) if 'ngspice-' in l)
    cli='/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
    version=subprocess.check_output([cli,'version'],text=True).strip()
    match=json.loads((folder/'matches.json').read_text())
    assert 0<=len(match)<=2
    def row(ch,mv,stop):
        runs=[read_case(folder,d,ch,mv,n,stop) for n in STEPS]
        return dict(channel=ch,input_mVpk=mv,runs=runs,**limits(*runs))
    rows=[]
    crossings=[]
    for channel,levels in [('clean',(*CLEAN,*EXTRA['clean'])),('drive',(*DRIVE,*EXTRA['drive'],*match))]:
        series=[row(channel,level,.05) for level in sorted(levels)]
        crossings.extend(markers(series))
        rows.extend(series)
    controls=[row(ch,level,.30) for ch,level in LONG]
    source_max={str(n):max(w['source']['THD_pct'] for r in rows+controls for v in r['runs']
                   if v['steps']==n for w in v['windows']) for n in STEPS}
    longrow=controls[0]['runs'][-1]['windows'][-1]
    base=RECORD['last_four_100ms'][-1]
    pairs=len(rows)+len(controls)
    return dict(status='Separate numerical comparison. No authorization for power, hardware or release.',
            solver=tool,kicad_version=version,numpy_version=np.__version__,python=sys.version.split()[0],
            source=REFERENCE.name,source_sha256=sha256(REFERENCE.read_bytes()).hexdigest(),
            warm_deck=RECORD['applied_deck_sha256'],constants_V=RAILS,return_ratio=GAIN,
            line_basis_V=198,frequency_Hz=1000,load_ohm=8,
            solver_runs=2*pairs,windows=4*pairs,span_pass=sum(r['within_span'] for r in rows+controls),
            span_fail=sum(not r['within_span'] for r in rows+controls),
            source_max_THD_pct=source_max,paired_match_levels_mVpk=match,
            full_model_same_final_window=dict(fundamental_W=base['power_W'],THD_pct=base['distortion_pct'],
               reduced_minus_full_W=longrow['fundamental_W']-base['power_W'],
               reduced_minus_full_points=longrow['THD_pct']-base['distortion_pct']),
            sweep=rows,markers=crossings,long_controls=controls,
            assembly_hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in sorted(HERE.glob('*.py'))
                             if p.name not in ('reader.py','verify.py')})

def tables(q):
    with (E/'harmonics.csv').open('w',newline='') as file,(E/'cycles.csv').open('w',newline='') as waves:
        out=csv.writer(file)
        cycle=csv.writer(waves)
        out.writerow(['channel','pickup_mVpk','max_step_us','stop_s','window_end_s','cycles','fundamental_W','total_AC_W','THD_pct','source_THD_pct',
                      'gain_dB','positive_crest_pct','negative_crest_pct','V5_grid_max_V','V6_grid_max_V',
                      *[f'H{i}_Vrms' for i in range(1,11)],*[f'H{i}_phase_deg' for i in range(1,11)]])
        cycle.writerow(['channel','pickup_mVpk','max_step_us','stop_s','phase_deg','phase_average_ac_V'])
        for pair in q['sweep']+q['long_controls']:
            for run in pair['runs']:
                key=[run['channel'],run['input_mVpk'],1000/run['steps'],run['stop_s']]
                for i,v in enumerate(run['phase_average_V']):
                    cycle.writerow([*key,i*360/256,f'{v:.10g}'])
                for w in run['windows']:
                    out.writerow([*key,w['end_s'],run['cycles'],w['fundamental_W'],w['total_AC_W'],w['THD_pct'],w['source']['THD_pct'],
                                w['gain_dB'],w['positive_crest_pct'],w['negative_crest_pct'],*w['grid_to_cathode_peak_V'],
                                *w['H1_to_H10_Vrms'],*w['phase_deg']])

if __name__=='__main__':
    data=compile_cases(Path(sys.argv[1]).resolve())
    (E/'results.json').write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
    tables(data)
    for key in ['solver_runs','windows','span_pass','span_fail','markers','full_model_same_final_window']:
        print(key,data[key])
