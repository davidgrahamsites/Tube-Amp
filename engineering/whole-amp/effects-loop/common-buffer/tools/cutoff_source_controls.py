"""Apply source removal and restoration to known welded and interrupting paths."""
import json

from cutoff_capture_control import simulate
from output_thermal_budget import RESULTS


def main():
    rows=[]
    for name,loss_ms,restore_ms,welded in (
        ('powered opening',None,None,False),
        ('early power loss with welded contact',2,None,True),
        ('power recovery with welded contact',2,6,True),
        ('power recovery with latched cutoff',2,6,False),
        ('power removed after settled opening',2.5,None,False),
        ('late power loss with welded contact',13,None,True),
    ):
        result=simulate(2,0,loss_ms,restore_ms,welded)
        rows.append(dict(case=name,source_loss_ms=loss_ms,source_restore_ms=restore_ms,
                         welded_actuator=welded,**result))
    (RESULTS/'cutoff-source-controls.json').write_text(json.dumps(dict(rows=rows),indent=1)+'\n')


if __name__=='__main__':
    main()
