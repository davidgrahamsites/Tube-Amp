"""Recenter the effective C7+C8+C9 sum. Hold the selected trim after one fit."""
from strong import *
TRIAL=(1198.,781.)


def run():
    data=board()
    cases=[]
    for case in ('lighter','heavier','nominal'):
        t,level=calibrate(data,case,TRIAL)
        net=variant(fixture(data,case,'held',t,bank=TRIAL),12500,'active')
        for f,n in [(20000,1200),(1000,600)]:
            row=one(net,f,n,1.35)
            print(case,f,n,row['values']['fx_return']['fund'],row['margin_V'],row['bridge_rail_room_V'],flush=True)
            cases.append(dict(case=case,trim_ohm=t,fit_Vrms=level,**row))
    return dict(report([Path(__file__),HERE/'loaded.py',HERE/'strong.py',MAIN,REVERB,F,bind.OUT]),
                trial_pF=TRIAL,rows=cases)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--check'],['--save'])
    store('refit',run())

