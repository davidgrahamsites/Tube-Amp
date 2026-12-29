"""Reject or retain one additional bleed resistor under the same power allocation."""
from twin import E,json,simulate,plans
def settings():
    cases=list(plans())
    # A closed sensor loop gives the same result for A or B. Include both directions.
    for phase in (.1,.7,1.2,1.8,2.4):
        yield 'phase',dict(cases[6][1],count=7,phase_us=phase)
    for i in (7,8):
        yield 'loss',dict(cases[i][1],count=7)
    for i in (9,10,13,14):
        yield 'boot',dict(cases[i][1],count=7)
    for i in (15,19,21):
        yield 'charged',dict(cases[i][1],count=7,added_nF=6.8)
    yield 'refine',dict(cases[6][1],count=7,ns=25)
    yield 'force',dict(cases[25][1],count=7,added_nF=6.8)
    yield 'both_open',dict(cases[24][1],count=7,added_nF=6.8)
if __name__=='__main__':
    rows=[]
    for i,(kind,p) in enumerate(settings()):
        r=simulate(kind,p)
        print(i,kind,r['delay_us'],r['min_bias_V'],r['receiver_W'],flush=True)
        rows.append(r)
    (E/'seven.json').write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
