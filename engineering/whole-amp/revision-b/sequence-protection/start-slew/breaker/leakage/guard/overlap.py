"""Compare the near-matched load transfer with the healthy current range."""
from run_range import protected
from testfeed import original,execute
from circuit import E,patch
import circuit
import sys,json

def probes():
    for bias in (19.75,19.8,19.85,19.9,20,20.1):
        for threshold in (.005,.002,.0005):
            yield 300,'overlap',dict(original[123][1],edge=.18,tau=17,absolute=.66,prior=bias,bus=300,fall_level=threshold)
if __name__=='__main__':
    with patch.object(circuit,'deck',protected):
        data=[execute(p)for p in probes()]
    for r in data:print(r['p']['prior'],r['p']['fall_level'],r['feed_us'])
    dest=E/'overlap.json'
    if '--save' in sys.argv:dest.write_text(json.dumps(data,allow_nan=False,indent=1)+'\n')
    assert data==json.loads(dest.read_text())
