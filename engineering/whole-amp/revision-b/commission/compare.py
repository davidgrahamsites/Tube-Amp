"""Use FB-344 calibrated records. Accept no raw scope codes, hardware calls or outputs."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import io
import numpy as np
from watts import metrics,comparison,require,positive

TOOLS=Path(__file__).resolve().parents[2]/'simulation'/'signal-checks'/'tools'
sys.path.insert(0,str(TOOLS))
from check_capture import analyze

RUN=('unit','revision','condition','fixture','measurement_chain','settings','source_check','load_evidence',
     'hot_resistance_ohm','resistance_bound_ohm','fundamental_bound_Vrms','THD_bound_points','uncertainty_budget',
     'baseline_before','baseline_after','filter_evidence','calibration','valid_low_V','valid_high_V',
     'max_half_change_fraction','max_phase_shift_deg','minimum_duration_s','tone_Hz','passband_Hz')
ROW=('run_id','csv','sha256','rate_Hz','capture_check','timing_check')
TEXT=RUN[:8]+RUN[12:17]
BASE=dict.fromkeys(RUN,'')
TEMPLATE={**BASE,'tone_Hz':1000,'minimum_duration_s':.1,'captures':[dict.fromkeys(ROW,'') for _ in range(4)]}


def meaningful(v):
    return type(v) is str and v.strip().lower() not in ('','unknown','tbd','na','n/a','-','pending','none')


def one(raw,x,r):
    rate=positive(r['rate_Hz'],'sample rate')
    f=positive(x['tone_Hz'],'tone')
    require(999<=f<=1001,'Check the measured 1 kHz test tone')
    band=positive(x['passband_Hz'],'passband')
    require(sha256(raw).hexdigest()==r['sha256'],'Capture digest has changed')
    received=analyze(raw,rate,f,10,band,x['calibration'],x['filter_evidence'])
    m=received['metrics']['signal']
    t=positive(x['minimum_duration_s'],'record length')
    require(t>=.1 and m['N']/rate+1e-12>=t and m['cycles']%2==0,
            'Use at least 100 ms and an even number of complete cycles')
    dat=np.loadtxt(io.BytesIO(raw),delimiter=',',skiprows=1)[:,1]
    require(m['N']%2==0,'Use an even number of samples')
    for limit in ('valid_low_V','valid_high_V'):
        require(type(x[limit]) in (float,int) and np.isfinite(x[limit]),'Check voltage range')
    require(x['valid_low_V']<float(dat.min())<float(dat.max())<x['valid_high_V'],
            'The waveform reaches a declared acquisition boundary')
    k=m['cycles']//2
    phasors=[np.fft.rfft(window)[k] for window in np.split(dat,2)]
    require(min(abs(z) for z in phasors)>1e-10,'Missing half-record tone')
    step=abs(abs(phasors[1])/abs(phasors[0])-1)
    delta=abs(float(np.angle(phasors[1]/phasors[0],deg=True)))
    require(step<=positive(x['max_half_change_fraction'],'level screen') and
            delta<=positive(x['max_phase_shift_deg'],'phase screen'),'Check settling, coherence and drift')
    return dict(info=r,summary=metrics(received,x),record=received,half_change_fraction=step,half_phase_change_deg=delta,
                peak_V=float(max(abs(dat))))


def review(config,reader):
    require(set(config)==set(TEMPLATE),'Wrong run fields')
    require(all(meaningful(config[k]) for k in TEXT),'Supply the actual setup and reference IDs')
    rows=config['captures']
    require(type(rows) is list and len(rows)==4 and all(set(r)==set(ROW) for r in rows),'Use the four capture fields')
    for q in rows:
        require(all(meaningful(q[k]) for k in ROW if k!='rate_Hz'),'Describe each record')
        positive(q['rate_Hz'],'rate')
    require(sorted(Counter(r['rate_Hz'] for r in rows).values())==[2,2],'Repeat at two distinct sample rates')
    for field in ('run_id','sha256','csv'):
        require(len({r[field].strip() for r in rows})==4,'Repeated '+field)
    results=[one(reader(r['csv']),config,r) for r in rows]
    return dict(setup=config,observations=results,comparison=comparison([r['summary'] for r in results]),
       caution='Resistive-load calculation only. Inspect the actual waveform, filtering, sources and error budget. No release.')


def run(p):
    root=p.resolve().parent
    def read(name):
        path=(root/name).resolve()
        require(path.parent==root and path.suffix.lower()=='.csv','Use local CSV files beside the setup record')
        return path.read_bytes()
    return review(json.loads(p.read_text()),read)


if __name__=='__main__':
    if len(sys.argv)!=2:
        raise SystemExit('Use compare.py path/to/run.json')
    try:
        print(json.dumps(run(Path(sys.argv[1])),indent=2,allow_nan=False))
    except (ValueError,TypeError,OSError,KeyError) as exc:
        raise SystemExit(str(exc))
