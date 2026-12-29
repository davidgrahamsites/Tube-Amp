"""Retry only interrupted isolated runs. Keep the initial status and every retry."""
import json
from solve import solve
from isolated import R,E

OUT=E/'retry.json'
def repeat():
    result=[]
    for i,row in enumerate(json.loads(R.read_text())):
        if 'incomplete' not in row:continue
        for trap,dt in [(False,.5),(True,1.),(True,.25),(False,.25)]:
            p=dict(row['case'],trap=trap)
            try:attempt=solve(p,dt*1e-6)
            except AssertionError as exc:
                if 'timestep too small' not in str(exc).lower():raise
                attempt=dict(incomplete=True,diagnostic=str(exc).split('stderr doAnalyses: TRAN: ')[-1].split("', 'stderr tran")[0].strip(),case=p,max_step_s=dt*1e-6)
            result.append(dict(index=i,**attempt))
            print(i,trap,dt,attempt.get('input_A'),attempt.get('diagnostic','')[-100:],flush=True)
            if 'incomplete' not in attempt:break
    OUT.write_text(json.dumps(result,allow_nan=False,indent=1)+'\n')
if __name__=='__main__':repeat()
