"""Extend weak-bias starts until the primary gate exceeds the upper knee."""
from twin import E,simulate,plans,json
def cases():
    for n in (6,7):
        yield 'boot',dict(list(plans())[9][1],count=n,ms=4.)
if __name__=='__main__':
    checks=[simulate(label,p) for label,p in cases()]
    print([(r['min_bias_V'],r['drive_V'],r['latch_V']) for r in checks])
    (E/'release.json').write_text(json.dumps(checks,indent=1,allow_nan=False)+'\n')
