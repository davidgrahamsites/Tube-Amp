"""Reject a copied capture, swapped source, or invalid data type before enabling T1."""
from terminal_frames import stream,path,play,CASES,E,json,sys,replace
from live_cycle import Sample,Status
from collections import Counter

def run():
    rejected=Counter()
    legal=0
    for n,k in [(1,0),(2,7)]:
        r=json.loads(path(CASES.index((n,k))).read_bytes())
        data=stream(r)
        assert play(n,data)
        legal+=1
        for i,pair in enumerate(data):
            for j,ch in enumerate(pair):
                for feed,other in [('buffer','direct'),('direct','buffer')]:
                    s=getattr(ch,feed)
                    changes=dict(wrong_lane=getattr(pair[1-j],feed),wrong_source=getattr(ch,other),
                        counter_type=replace(s,counter=float(n)),index_type=replace(s,index=float(i)),
                        count_type=replace(s,count=True),early=replace(s,start_us=s.start_us-1),
                        late=replace(s,start_us=s.start_us+1),timestamp_type=replace(s,end_us=float(s.end_us)),
                        missing=None)
                    for key,change in changes.items():
                        trial=data.copy()
                        items=list(pair)
                        items[j]=replace(ch,**{feed:change})
                        trial[i]=tuple(items)
                        assert not play(n,trial)
                        rejected[key]+=1
        for i in range(71):
            for status in (None,Status(float(n)),Status(True)):
                assert not play(n,data,failure=(i,status))
                rejected['status']+=1
        for invalid in (None,33500.,'33500',True):
            assert not play(n,data,transfer=(True,True,True,invalid))
            rejected['time']+=1
    assert sum(rejected.values())==5474 and legal==2
    return dict(rejected=rejected,valid=legal,blocked=sum(rejected.values()),hardware=False,release=False)

if __name__=='__main__':
    assert __debug__
    out=run()
    raw=json.dumps(out,allow_nan=False,indent=1,sort_keys=True)+'\n'
    target=E/'frame-review.json'
    if sys.argv[1:]==['--save']:target.write_text(raw)
    assert target.read_text()==raw
    print(out)
