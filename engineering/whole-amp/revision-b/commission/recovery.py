"""Review recovery coverage in an existing continuous winding capture. No live controls."""
from pathlib import Path
import json
import sys
import re
import winding_events as events


def threshold(view,track):
    """Map the first possible and forced samples to their intervals without inferring a cause."""
    windows=view['segments']
    overall=view['summary'][track]
    def when(sample):
        if sample is None:return None
        if track=='slow' and sample<windows[0]['first']:
            return dict(sample=sample,stage='before',event=0)
        span,=[row for row in windows if row['first']<=sample<row['stop']]
        return dict(sample=sample,stage=span['stage'],event=span['event'])
    a=when(overall['earliest_possible_index'])
    b=when(overall['forced_by_index'])
    if b is not None:
        assert a is not None and a['sample']<=b['sample']
    stage=None
    if a and b and (a['stage'],a['event'])==(b['stage'],b['event']):
        stage=[a['stage'],a['event']]
    return dict(first_possible=a,forced_by=b,common_interval=stage,comparison=overall['comparison'])


def report(view,required_samples):
    if type(required_samples) is not int or required_samples<=0:
        raise ValueError('Specify the required number of usable recovery samples')
    if any(view[k] is not False for k in ('release','operation_authorized','hardware_verified')):
        raise ValueError('Use the unapproved saved record')
    rate=view['summary']['recorded_rate_Hz']
    assert rate==events.w.RATE
    recovery=[]
    for segment in view['segments']:
        if segment['stage']!='recovery':continue
        n=segment['stop']-segment['first']
        recovery.append(dict(event=segment['event'],first=segment['first'],stop=segment['stop'],
            usable=n,duration_ms=1000*n/rate,missing=max(0,required_samples-n)))
    assert len(recovery)>=2 and view['segments'][-1]['stop']==recovery[-1]['stop']
    adequate=not any(s['missing'] for s in recovery)
    results={}
    for tag in ('fast','slow'):
        v=threshold(view,tag)
        # A recorded lower-bound crossing survives truncation. Missing data cannot rule one out.
        v['record_decision']=v['comparison'] if adequate or v['comparison']=='reached' else 'incomplete'
        results[tag]=v
    return dict(hardware_verified=False,operation_authorized=False,release=False,sample_Hz=rate,
        required_samples=required_samples,recorded_every_recovery=adequate,coverage=recovery,results=results,
        source=view['source'],marker_basis=view['marker_basis'],
        hashes={k:view[k] for k in ('csv_sha256','metadata_sha256','events_sha256')},
        scope='Read the entire valid record. The requested sample count is a minimum coverage check. A reading belongs to the marked interval. Timing error, physical cause, operation and safe duty remain separate.')


def read(csv,metadata,markers,required):
    if not re.fullmatch('[1-9][0-9]{0,11}',required):
        raise ValueError('Use a positive decimal count of usable samples per recovery')
    return report(events.read(csv,metadata,markers),int(required))


if __name__=='__main__':
    if len(sys.argv)!=5:raise SystemExit('Supply samples.csv metadata.json events.json and a minimum recovery sample count')
    print(json.dumps(read(*map(Path,sys.argv[1:4]),sys.argv[4]),indent=1,allow_nan=False))
