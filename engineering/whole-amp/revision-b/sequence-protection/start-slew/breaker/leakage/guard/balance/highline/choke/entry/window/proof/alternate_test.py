"""Invert the three live current levels on the next request and check a prior replay."""
import paired_port as d
from paired_port import t,patch,json,sys

def net(case):
    raw=d.dual_net(case)
    if case[0] in ('no_test','stuck_high'):
        return raw
    a='1.02m 1 3m 1 3.02m 2 5m 2 5.02m 1 7m 1'
    b='1.02m 2 3m 2 3.02m 1 5m 1 5.02m 2 7m 2'
    assert raw.count(a)==1
    return raw.replace(a,b)

def path(i):
    return t.E/f'alternate-{i:03d}.json'

def run(i):
    with patch.object(t,'net',net):
        return t.run(t.specs[i],2.e-6)

if __name__=='__main__':
    assert __debug__
    i=int(sys.argv[1])
    row=run(i)
    out=json.dumps(row,indent=1,allow_nan=False)+'\n'
    if sys.argv[2:]==['--save']:path(i).write_text(out)
    assert path(i).read_text()==out
    print(i,row['case'],[round(float(m['span_V'][0]),3)for m in row['marks']])
