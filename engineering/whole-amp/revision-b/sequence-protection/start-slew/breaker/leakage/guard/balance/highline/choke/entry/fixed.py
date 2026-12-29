"""Compare fixed charge resistors with the extra lead section."""
import sys,json
import restart_study as run
from check_start_detector_window import indicated_peak

def cases():
    # Offset the two commands together on the last four comparisons.
    for ohm in [1180.,1200.,1300.,1360.,1500.]:
        for v in (132,242):
            for first,last in ((1.5,3.),(2.5,4.)):
                yield (v,90,1,'muted_idle'),ohm,first,last

def key(i):
    return run.e.HERE/f'fixed-{i:02d}.json'

if __name__=='__main__':
    assert __debug__
    i=int(sys.argv[1])
    case,r,a,b=list(cases())[i]
    rec=run.run(case,run.clamp.read_model(run.DEFAULT),False,r,a,b,step=float(sys.argv[2]))
    rec.update(resistance=r,first=a,last=b)
    txt=json.dumps(rec,indent=1,allow_nan=False)+'\n'
    if sys.argv[3:]==['--save']:
        key(i).write_text(txt)
    assert txt==key(i).read_text()
    print(i,r,a,round(indicated_peak(rec['marks'][3]['peak_V'],1.)[1],3))
