"""Try one feedback capacitor with the B1 5.76 kΩ and 5 kΩ gain adjustment. Freeze the trim."""
from pathlib import Path
import sys
import leg_trial as v

# Effective pF, including board stray. Initial simulations are selection targets only.
TABLE={
    1000:{.5:792.5,.6:788.5,.7:784.5},
    500:{.5:769.,.6:766.,.7:763.},
    0:{.5:747.5,.6:745.5,.7:743.25}}
FIXED=(5760.,5000.)


def cases(mode='screen',table=TABLE,divider=.0015):
    for pf,settings in table.items():
        for lo in (.7,.5,.6):
            for hz,n in v.RATE[mode]:
                for side in (0,1):
                    q=v.arrange(v.TRIAL,pf,lo,side,hz,n,1200.,settings[lo],fixed=FIXED)
                    q['allowance']['divider']=divider
                    yield q


def run(root,targets):
    s=v.Session(root)
    for target in targets:
        mode,*only=target.split(':')
        done=0
        for req in cases(mode):
            if only and v.identity(req) not in only:continue
            s.get(req)
            done+=1
        assert done==len(only) if only else done==18*len(v.RATE[mode])


if __name__=='__main__':run(Path(sys.argv[1]),sys.argv[2:]or['screen'])
