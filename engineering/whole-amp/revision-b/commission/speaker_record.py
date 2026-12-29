"""Read four simultaneous terminal-voltage and current-sensor voltage records from disk."""
from collections import Counter
from pathlib import Path
import io
import json
import sys
import numpy as np
import compare
from watts import require,positive
from reactive import reduce_pair,summarize

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from reduce_return_winding_power_balance import power_bounds

TEXT=compare.TEXT+('speaker_id','cabinet','load_connection','current_conversion','polarity_check',
                   'deskew_record','channel_isolation','delay_and_phase_budget','simultaneity_evidence')
RANGES=('terminal_min_V','terminal_max_V','sense_min_V','sense_max_V')
VALUES=('sensor_V_per_A','waveform_bound_Vrms','waveform_bound_Arms','relative_delay_bound_s',
        'phase_bound_deg','max_half_change_fraction','max_phase_shift_deg','passband_Hz')
ROLE='input_V = speaker terminal voltage. output_V = calibrated sensor voltage. Positive current enters the positive terminal.'
TEMPLATE={**dict.fromkeys(TEXT+RANGES+VALUES,''),'channel_map':ROLE,
          'tone_Hz':1000,'minimum_duration_s':.1,'captures':[dict.fromkeys(compare.ROW,'') for _ in range(4)]}


def check_setup(q):
    require(type(q) is dict and set(q)==set(TEMPLATE) and q['channel_map']==ROLE,'Check terminal and sensor roles')
    require(all(compare.meaningful(q[k]) for k in TEXT),'Identify calibration, fixture, polarity, clock and limits')
    for k in VALUES:positive(q[k],k)
    require(q['max_phase_shift_deg']<180 and q['phase_bound_deg']<=180 and q['max_half_change_fraction']<1,
            'Check phase and drift limits')
    require(999<=positive(q['tone_Hz'],'test tone')<=1001 and positive(q['minimum_duration_s'],'record length')>=.1,
            'Use at least 100 ms of a measured 1 kHz tone')
    require(all(type(q[k]) in (int,float) and np.isfinite(q[k]) for k in RANGES),'Check voltage limits')
    rows=q['captures']
    require(type(rows) is list and len(rows)==4 and all(type(r) is dict and set(r)==set(compare.ROW) for r in rows),
            'Supply four records')
    for r in rows:
        positive(r['rate_Hz'],'rate')
        require(all(compare.meaningful(r[k]) for k in compare.ROW if k!='rate_Hz'),'Capture evidence missing')
    require(sorted(Counter(r['rate_Hz'] for r in rows).values())==[2,2],'Repeat at two different sample rates')
    for field in ('run_id','csv','sha256'):
        require(len({x[field].strip() for x in rows})==4,'Repeated '+field)


def one(raw,r,q):
    rate=r['rate_Hz']
    record=compare.analyze(raw,rate,q['tone_Hz'],10,q['passband_Hz'],q['calibration'],
                           q['filter_evidence'],simultaneous=True)
    require(record['file_sha256']==r['sha256'],'File digest has changed')
    voltage=record['metrics']['input']
    require(voltage['N']/rate+1.e-12>=q['minimum_duration_s'],'Too short')
    _,v,s=np.loadtxt(io.BytesIO(raw),delimiter=',',skiprows=1,comments=None).T
    for k,x in (('terminal',v),('sense',s)):
        require(q[k+'_min_V']<float(min(x))<float(max(x))<q[k+'_max_V'],
                'Check headroom on '+k+' channel')
    result=reduce_pair(v,s/q['sensor_V_per_A'],rate,voltage['cycles'],q,power_bounds)
    require(abs(result['voltage_THD_pct']-voltage['THD_pct'])<1.e-8 and
            abs(result['current_THD_pct']-record['metrics']['output']['THD_pct'])<1.e-8,'Harmonic mismatch')
    return dict(info=r,calibrated_voltages=record,speaker=result)


def review(q,reader):
    check_setup(q)
    observations=[one(reader(x['csv']),x,q) for x in q['captures']]
    return dict(setup=q,observations=observations,comparison=summarize([x['speaker'] for x in observations]),
        scope='Signed speaker terminal measurements at one condition. Check timing, aliasing, actual calibration and polarity independently. No resistance estimate from nominal impedance. No power rating or approval.')


def run(path):
    root=path.resolve().parent
    def read(name):
        file=(root/name).resolve()
        require(file.parent==root and file.suffix.lower()=='.csv','Use only local CSV files beside this record')
        return file.read_bytes()
    return review(json.loads(path.read_text()),read)


if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Use speaker_record.py path/to/run.json')
    try:print(json.dumps(run(Path(sys.argv[1])),indent=2,allow_nan=False))
    except (ValueError,OSError,KeyError,TypeError,OverflowError) as exc:raise SystemExit(str(exc))
