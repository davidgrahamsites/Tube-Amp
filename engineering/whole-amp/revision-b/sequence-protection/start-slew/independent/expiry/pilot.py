from trial import setting,E
from meter import simulate,json
def cases():
    for delay in (5,8,12):
        yield 'distance',setting(delay_us=delay)
    yield 'weak',setting(event='boot',ms=.8,weak=True,cap=3.8,short_ch=False,bleed='',failed='',force=False,oc=True,corner=0,od=0.)
    yield 'late',setting(supervisor_us=120)
if __name__=='__main__':
    records=[]
    for i,(k,p) in enumerate(cases()):
        r=simulate(k,p)
        print(i,k,r['delay_us'],r['min_bias_V'],r['latch_V'],r['ports']['balance_A'],flush=True)
        records.append(r)
    (E/'pilot.json').write_text(json.dumps(records,indent=1,allow_nan=False)+'\n')
