"""Measure rail threshold timestamps separately. Repeat the adverse DC linear case."""
from trial import chosen,E
from meter import simulate,json

def cases():
    for rb in (4700,4020,3900):
        yield 'timed',chosen(event='rise',ms=3,force='dc',initial=285.424,od=.021,rb=rb,ns=25)
    yield 'full',chosen(event='rise',ms=3,force='dc',initial=285.424,od=.020,ns=25)
    for t in (10,90):
        yield 'one_off',chosen(force='dc',stuck='A',failed='',supervisor_us=t,ns=25)
        yield 'one_off',chosen(force='dc',stuck='B',failed='',bleed='A',supervisor_us=t,ns=25)

if __name__=='__main__':
    rows=[]
    for i,(k,p) in enumerate(cases()):
        r=simulate(k,p,True)
        rows.append(r)
        print(i,k,r['rail_V'],r['delay_us'],r['datum_us'],flush=True)
    (E/'markers.json').write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
