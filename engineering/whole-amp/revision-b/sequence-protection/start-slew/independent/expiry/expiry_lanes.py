"""Write compact per-lane results. No raw waveform archives."""
from trial import plans,E
from meter import simulate,json,sys
def solve(factory,lane,prefix):
    rows=[]
    for i,(label,p) in enumerate(factory()):
        if i%2!=lane:continue
        r=simulate(label,p)
        rows.append(dict(index=i,**r))
        print(i,label,round(r['delay_us'] or 0,4),round(r['latch_V'],4),round(r['rail_V'],4),flush=True)
        (E/f'{prefix}-{lane}.json').write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
if __name__=='__main__':
    solve(plans,int(sys.argv[1]),'replay')
