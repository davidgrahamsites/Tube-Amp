"""Run the original loaded analysis on the time interval after the pretest."""
from combined_port import *

def path(i):
    return E/f'combined-{i:02d}.json'

def check(i,row):
    with joined(i):
        margin,v=loaded.check(i,row)
    assert row['continuous']['cycle']==settings(i)[0] and all(v)
    assert row['continuous']['command'].split()[2]=='14.0335'
    assert row['continuous']['pretest_margin_V']==authorize(row['continuous'])>0
    return margin

def run(i,attempt):
    sp=a.e.simulate.sp
    send,vector=sp.cmd,sp.vector
    status={}
    def cmd(s):
        if s.startswith('save i(va)'):
            s+=' i(vproofread) v(line)'
        if s.startswith('tran '):
            body=s.split()
            assert body[2]=='14'
            body[2]='14.0335'
            s=' '.join(body)
            status['command']=s
        val=send(s)
        if s.startswith('tran '):
            end,q=readback(i,vector)
            status.update(q)
            status.update(pretest_margin_V=authorize(q),offset=end)
        return val
    def restore(k):
        values=np.asarray(vector(k))[status.get('offset',0):]
        if k=='time' and 'offset'in status:
            values=values-float(TURN)
            assert abs(values[-1]-14)<1.e-10
            values[-1]=14.
        return values
    with joined(i),patch.object(sp,'cmd',cmd),patch.object(sp,'vector',restore):
        row,margin,v=loaded.generate(i,attempt)
    row.update(continuous=status)
    return row

if __name__=='__main__':
    assert __debug__
    i=int(sys.argv[1])
    q=run(i,int(sys.argv[2]))
    print(i,check(i,q),q['result']['max_A'],q['continuous']['pretest_margin_V'],flush=True)
    data=json.dumps(q,allow_nan=False,indent=1)+'\n'
    if sys.argv[3:]==['--save']:path(i).write_text(data)
    assert path(i).read_text()==data
