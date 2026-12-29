"""Hold the calibrated leg resistance and shift its fixed portion in the model."""
from fit import *
import fit,soak,validate,compare,strong

def gain_case(tag,case):
    info,net=soak.retune(tag,case)
    return info['trim_ohm'],net

def switched(tag,case,step):
    BANKS[tag]=CONTROL
    def gain_deck(data,c,bank):
        assert c==case and bank==CONTROL
        return gain_case(tag,c)
    with patch.object(fit,'deck',gain_deck),patch.object(recovered,'prepare',fit.prepare):
        doc=recovered.calculate(tag+'-'+case,int(step),2 if case=='heavier' else 3)
    return doc

def sweeps(tag):
    shift={'limited':430,'span':280}[tag]
    def new_fit(data,name):
        ohms,v=calibrate(data,name,CONTROL)
        assert 110.6<ohms-shift<4359.4
        return ohms-shift,v
    def new_case(data,name,stage,t,**kw):
        net=fixture(data,name,stage,t+shift,bank=CONTROL,**kw)
        if stage=='held':
            cfg,ref=soak.retune(tag,name)
            net=sw.replace(net,'RLOW1',cfg['thermal_RLOW1'])
            if not kw:assert variant(net,12500,'active')==ref
        return net
    with patch.multiple(compare,calibrate=new_fit,fixture=new_case):
        doc=compare.calculate()
    for row in doc['rows']:del row['graph_dB']
    assert len(doc['rows'])==30
    return doc

if __name__=='__main__':
    assert __debug__
    tag,case,step=sys.argv[1:4]
    done=Event()
    Thread(target=monitor,args=(done,),daemon=True).start()
    try:
        if case=='tone':doc=sweeps(tag)
        elif case=='avg':
            runs=[]
            for c in CASES:
                t,net=gain_case(tag,c)
                for hz,n in [(20000,1200),(1000,600)]:
                    result=strong.one(net,hz,n,1.35)
                    assert result['bridge_rail_room_V']>0
                    runs.append(dict(case=c,trim_ohm=t,**result))
                    print(c,hz,result['margin_V'],flush=True)
            doc=dict(rows=runs)
        else:doc=switched(tag,case,step)
    finally:done.set()
    write('-'.join([tag,case,step]),doc)
    print(tag,case,step,'complete',flush=True)
