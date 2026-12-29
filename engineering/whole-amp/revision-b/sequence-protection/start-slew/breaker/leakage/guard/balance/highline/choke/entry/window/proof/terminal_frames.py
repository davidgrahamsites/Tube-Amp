"""Validate the terminal sequence and restore the two independent model inputs."""
from request_code import CASES,path,net,levels,t,HERE as E,sys,json,START_US,SLOT_US
from live_cycle import Channel,Sample,Request,Status,expected
from proof_bounds import scores,current
from dataclasses import replace

def values(row):
    return row['marks']+row['code']+[row['off']]

def records(complete=True):
    rows={}
    for j,(cycle,i)in enumerate(CASES):
        if not complete and not path(j).exists():continue
        r=json.loads(path(j).read_bytes())
        assert r['cycle']==cycle and r['index']==i and list(t.specs[i])==r['case']
        assert r['sha256']==t.sha256(net(cycle,i).encode()).hexdigest()
        assert r['bank_V']<.001 and r['choke_A']<1.e-6
        assert len(values(r))==70
        assert (cycle,i)not in rows
        rows[(cycle,i)]=r
    return rows

def bounds(row):
    low_v=low_i=possible_v=possible_i=1e6
    for w,(end,level)in zip(values(row),expected(row['cycle']),strict=True):
        assert end==w['end_us']
        s=scores(w['span_V'],level,1.,.12,28.31)
        a=current(w['span_mA'],level)
        low_v=min(low_v,s['margin'])
        low_i=min(low_i,a['margin'])
        possible_v=min(possible_v,s['possible_margin'])
        possible_i=min(possible_i,a['possible_margin'])
    return dict(normal=low_v>0 and low_i>0,possible=possible_v>=0 and possible_i>=0,
                margin_V=low_v,margin_mA=low_i,miss_V=-possible_v,miss_mA=-possible_i)

def stream(row,as_cycle=None):
    n=row['cycle'] if as_cycle is None else as_cycle
    def pair(i,m):
        def make(ch,port):
            # Model both channels against the same electrical trace. Distinct
            # records let the replay test exchange only one channel or source.
            end=m['end_us']
            return Sample(n,i,end,tuple(m['span_V']),tuple(m['span_mA']),
                          ch,port,end-(100 if 5<=i<69 else 200))
        return tuple(Channel(ch,make(ch,'buffer'),make(ch,'direct'))for ch in 'AB')
    return [pair(i,m)for i,m in enumerate(values(row))]

def play(n,data,transfer=(True,True,True,33000),failure=None):
    g=Request(n-1)
    st=Status(n)
    assert g.begin(n,st)
    for j,pair in enumerate(data):
        if not g.clock(failure[1]if failure and failure[0]==j else st,pair):
            break
    ok=g.transfer(failure[1]if failure and failure[0]==70 else st,*transfer)
    assert not g.transfer(st,True,True,True,33000)
    assert not g.begin(n,st)
    return ok

def summarize(rows):
    good=[]
    bad=[]
    for (n,i),row in rows.items():
        v=bounds(row)
        assert play(n,stream(row))==v['normal']==v['possible']==(i<8),(n,i,v)
        (good if i<8 else bad).append((n,i,v))
    return dict(accepted=len(good),blocked=len(bad),
        margin_V=min((x['margin_V']for n,i,x in good),default=None),
        margin_mA=min((x['margin_mA']for n,i,x in good),default=None),
        miss_V=min((x['miss_V']for n,i,x in bad),default=None),
        highest_J=max((rows[n,i]['energy_J']for n,i,_ in good),default=None),
        all_max={k:max(row[k]for row in rows.values()) for k in
            ('bank_V','choke_A','peak_V','peak_W','energy_J')})

if __name__=='__main__':
    raw=records(False)
    for tag,keys in [('main',CASES[:272]),('replay',CASES[272:])]:
        group={k:raw[k]for k in keys if k in raw}
        if group:
            r=summarize(group)
            print(tag,len(group),r['accepted'],r['blocked'],r['margin_V'],r['miss_V'])
