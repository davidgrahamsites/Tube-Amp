"""Use two existing endpoints to check whether 780 pF could recover the low edge."""
from strong import *


def run():
    data=board()
    rows=[]
    for name in ENDPOINTS:
        bank=(1198.,780.)
        t,v=calibrate(data,name,bank)
        deck=variant(fixture(data,name,'held',t,bank=bank),12500,'active')
        resp=one(deck,20000,1200,1.35)
        print('trial',name,t,resp['margin_V'],flush=True)
        rows.append(dict(case=name,trim_ohm=t,fit_Vrms=v,**resp))
    return dict(report([Path(__file__),HERE/'loaded.py',HERE/'strong.py',MAIN,REVERB,F,bind.OUT]),
                trial_pF=bank,rows=rows)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--check'],['--save'])
    store('margin',run())

