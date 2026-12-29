"""Calculate terminal drop along the existing and trial FX_TRIM copper only."""
from routes import *
from adapter import finish
from foil import analyze

def trace(b,step):
    row=analyze('main',finish(b),('trim','R909.1','RV901.1','FX_TRIM',.01,step,None,'probe'))
    assert row['residual']<1.e-6 and not row['warnings']
    assert abs(row['watts']-row['mohm']*1.e-7)<1.e-11
    return {k:row[k]for k in ['mohm','watts','hole_W','residual','warnings']}

def check():
    k='main'
    b,h=read(k)
    f=jobs.BASE/k/(jobs.BOARDS[k]+'.kicad_pcb')
    assert digest(f)==h
    a=json.loads((E/'routes.json').read_bytes())['boards'][k]
    assert a['original']==h
    assert json.loads(json.dumps(route(b,'FX_TRIM','transfer')))==a['results']['FX_TRIM']['planned']
    with tempfile.TemporaryDirectory(prefix='fb516-')as d:
        target=Path(d)/f.name
        target.write_text(build(f.read_text(),b,PAIRS[k]))
        alt=load_board(target)
        out=[]
        for step in [.075,.05,.025]:
            ref=trace(b,step)
            test=trace(alt,step)
            change=test['mohm']-ref['mohm']
            out.append(dict(step=step,original=ref,trial=test,delta_mohm=change,
                            fractional_ppm=1000*change/(5760.+2091.)))
            print(step,ref['mohm'],test['mohm'],out[-1]['fractional_ppm'],flush=True)
    return dict(source=h,data=out,signal_performance=False,issued=False)

if __name__=='__main__':
    assert __debug__
    name=E/'trim.json'
    txt=json.dumps(check(),allow_nan=False,sort_keys=True,indent=1)+'\n'
    if sys.argv[1:]==['--save']:name.write_text(txt)
    assert name.read_text()==txt
