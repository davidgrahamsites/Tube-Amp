"""Test the resistance interval between the sampled and falling-current thresholds."""
from watch import cases,attempt,patch,sys
def family():
    for bias in [20,18,16,14]:
        for extra in (200,250,300,350,400,450,500,600,700,850):
            for phase in (0,20):
                yield phase,'extra',dict(cases.C,prior=bias,phase=phase,rs=95,trip=.024,ron=2,cp=300,extra=extra)
if __name__=='__main__':
    with patch.object(cases,'cases',lambda _:family()),patch.object(cases,'attempt',attempt):
        cases.run('extra',int(sys.argv[1]),2)
