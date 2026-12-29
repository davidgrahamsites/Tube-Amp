"""Replay the earlier 25 ppm/K gain resistor class at the vulnerable low end."""
import fit
from fit import *
import strong

def former(data,case,bank):
    assert case=='heavier' and bank==CONTROL
    t,net=deck(data,case,bank)
    for name,ohms in [('RLOW1',5760*(1+.0015)+t*(1+.006)),('RLOW2',38200*(1-.0015))]:
        net=sw.replace(net,name,ohms)
    return t,net

if __name__=='__main__':
    assert __debug__ and sys.argv[1] in ('avg','switch')
    BANKS['legacy']=CONTROL
    done=Event()
    Thread(target=monitor,args=(done,),daemon=True).start()
    try:
        if sys.argv[1]=='avg':
            t,net=former(board(),'heavier',CONTROL)
            result=dict(case='heavier',trim_ohm=t,**strong.one(net,20000,1200,1.35))
        else:
            with patch.object(fit,'deck',former),patch.object(recovered,'prepare',prepare):
                result=recovered.calculate('legacy-heavier',10,2)
    finally:done.set()
    write('grade-'+sys.argv[1],result)
    print(sys.argv[1],result['margin_V'])
