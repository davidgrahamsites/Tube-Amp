"""Run the unchanged comparison circuits with the new totals. Preserve earlier evidence."""
from fit import *
import compare,strong
def averaged(tag):
    data=board()
    bank=BANKS[tag]
    runs=[]
    tests=[(case,20000,1200) for case in CASES]
    if tag=='joint':
        tests.extend((c,1000,600) for c in ('nominal',*CASES))
        tests.append(('nominal',20000,1200))
    for case,hz,steps in tests:
        t,net=deck(data,case,bank)
        result=strong.one(net,hz,steps,1.35)
        assert result['bridge_rail_room_V']>0
        print(tag,case,hz,result['values']['fx_return']['fund'],result['margin_V'],flush=True)
        runs.append(dict(case=case,trim_ohm=t,**result))
    return dict(target_pF=bank,rows=runs)
def sweep_trial(tag):
    def new_fit(*a,**kw):return calibrate(*a,**kw,bank=BANKS[tag])
    def new_case(*a,**kw):return fixture(*a,**kw,bank=BANKS[tag])
    with patch.multiple(compare,calibrate=new_fit,fixture=new_case):
        doc=compare.calculate()
    prior=read(B/'evidence/limit.json')
    assert prior['board']==doc['board'] and doc['prior']==prior['prior']
    for a,b in zip(doc['rows'],prior['rows']):
        assert all(a[k]==b[k]for k in ('case','condition','state','presence_ohm'))
        del a['graph_dB']
    assert len(doc['rows'])==30
    doc['target_pF']=BANKS[tag]
    return doc
if __name__=='__main__':
    assert __debug__ and len(sys.argv)==4
    job,tag=sys.argv[1:3]
    assert tag in ('pulse','joint')
    x={'avg':averaged,'tone':sweep_trial}[job](tag)
    write(job+'-'+tag,x)
