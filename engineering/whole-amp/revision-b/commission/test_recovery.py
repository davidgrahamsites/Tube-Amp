"""Show how an incomplete synthetic capture can hide a crossing in recovery."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json
import sys
import numpy as np
import recovery as r
import test_winding as base

RATE=r.events.w.RATE
PAD=r.events.w.SKEW
NEEDED=9600


def run(hz):
    # The markers describe the command. Current rises separately after the last marker.
    n=RATE//10
    end=PAD+8*n
    stop=end+NEEDED+PAD
    phi=np.sin(.13+2*np.pi*hz*np.arange(stop)/RATE)
    scale=np.full(stop,.48)
    marks=[[PAD+3*n,PAD+4*n],[PAD+7*n,end]]
    for a,b in marks:scale[a:b]=.6
    scale[end:]=.86
    codes=np.rint(np.abs(phi)*scale*r.events.w.SHUNT/r.events.w.LSB).astype(int)
    assert np.max(codes)<8388607
    meta=base.config(hz,.48)
    meta['source']='Synthetic delayed response. No instrument.'
    def check(length):
        count=end+length+PAD
        raw=base.exported(codes[:count],.14*phi[:count]).encode()
        marker=dict(csv_sha256=sha256(raw).hexdigest(),events=marks,basis='Synthetic command samples')
        with TemporaryDirectory() as work:
            paths=[Path(work)/p for p in ('samples.csv','meta.json','events.json')]
            for f,d in zip(paths,[raw,json.dumps(meta).encode(),json.dumps(marker).encode()],strict=True):
                f.write_bytes(d)
            q=r.read(*paths,str(NEEDED))
        assert q['coverage'][-1]['usable']==length
        assert q['coverage'][-1]['missing']==NEEDED-length
        assert q['recorded_every_recovery']==(length==NEEDED)
        assert not q['release'] and q['results']['fast']['comparison']=='below'
        return q
    short=check(32)
    full=check(NEEDED)
    slow=full['results']['slow']
    a,b=(slow[k]['sample']-end for k in ('first_possible','forced_by'))
    assert 32<a<b<NEEDED
    assert slow['common_interval']==['recovery',2]
    assert short['results']['slow']['comparison']=='below'
    assert short['results']['slow']['record_decision']=='incomplete'
    partial=check(b+1)
    assert partial['results']['slow']['record_decision']=='reached'
    assert not partial['recorded_every_recovery']
    return dict(hz=hz,first_ms=1000*a/RATE,forced_ms=1000*b/RATE,short=short,partial=partial,full=full)


def validate():
    invalid=['0','-1','+1',' 1','1.0','1e6','12_000','', '1000000000000']
    for value in invalid:
        try:r.read(None,None,None,value)
        except ValueError:continue
        raise AssertionError(value)
    files=[Path(x.__file__) for x in (r,r.events,r.events.reader,r.events.w,base)]+[Path(__file__)]
    return dict(release=False,hardware_verified=False,physical_records=0,synthetic=True,
        tests=[run(hz) for hz in (50,60)],invalid=len(invalid),
        hashes={k.name:sha256(k.read_bytes()).hexdigest() for k in files})


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--write'],['--check'])
    result=validate()
    file=base.E/'winding-recovery.json'
    s=json.dumps(result,allow_nan=False,indent=1)+'\n'
    if sys.argv[1]=='--write':file.write_text(s)
    assert file.read_text()==s
    print([(q['hz'],q['first_ms'],q['forced_ms']) for q in result['tests']],result['invalid'])
