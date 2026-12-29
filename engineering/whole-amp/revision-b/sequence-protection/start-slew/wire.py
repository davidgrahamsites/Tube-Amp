"""Remove the shorted diode from the circuit. Compare against the interrupted 10 mΩ models."""
import json
from isolated import R,E
from solve import solve

OUT=E/'wire.json'
def replay():
    result=[]
    for i,row in enumerate(json.loads(R.read_text())):
        if i not in (10,22,34):continue
        for dt in (.5,.125):
            p=dict(row['case'],short_exact=True)
            try:r=solve(p,dt*1e-6)
            except AssertionError as exc:
                if 'timestep too small' not in str(exc).lower():raise
                r=dict(incomplete=True,diagnostic=str(exc).split('stderr doAnalyses: TRAN: ')[-1].split("', 'stderr tran")[0].strip(),case=p,max_step_s=dt*1e-6)
            result.append(dict(index=i,**r))
            print(i,dt,r.get('input_A'),r.get('opening_us'),r.get('diagnostic','')[-100:],flush=True)
    OUT.write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
if __name__=='__main__':replay()
