"""Record maker hole recommendations separately from the library shape and actual seating."""
from references import OUT,digest,COMP,home
import json,sys,collections
def read(k):return json.loads((OUT/(k+'.json')).read_text())
def drawings():
    sources={}
    for count,number in enumerate(['1766770','1766783','1766796','1766806','1766819'],2):
        url='https://www.phoenixcontact.com/en-pc/products/pcb-header-gmstbva-25-'+str(count)+'-g-762-'+number
        sources[number]=dict(maker='Phoenix Contact',url=url,positions=count,drill=[1.4,1.4],rule='Nominal hole. Obtain the finished plating limits.',pin=[1,1])
    sources['1755765']=dict(maker='Phoenix Contact',url='https://www.phoenixcontact.com/en-ca/products/pcb-header-mstbva-25-5-g-508-1755765',positions=5,drill=[1.4,1.4],rule='Nominal hole. Obtain the finished plating limits.',pin=[1,1])
    for series,count in [('XH',2),('XH',3),('XH',5),('PH',2),('PH',4),('EH',2)]:
        part='B'+str(count)+'B-'+series+('-K-S'if series=='PH'else'-A')+'(LF)(SN)'
        hole=[.7,.8] if series=='PH'else [.95,1.05] if series=='XH'and count==2 else [.9,1.]
        url='https://www.jst-mfg.com/product/pdf/eng/e'+series+'.pdf#page='+('1' if series=='PH'else'2')
        sources[part]=dict(maker='JST',url=url,positions=count,drill=hole,rule='Top entry. Verify finished hole, material and insertion force with the chosen board maker.')
        if series=='XH':
            path=COMP/'evidence/JST-XH.pdf'
            sources[part].update(file=home(path),sha256=digest(path))
    return sources
def verify():
    native=read('native')['boards']
    probes=read('library')
    models=read('models')
    lookup={x['board']+'/'+x['ref']:x['mpn'] for x in models['places']}
    documents=drawings()
    checked={}
    types=collections.Counter()
    for key,items in probes['contacts'].items():
        failed=[p for p,t,m in items if m is None or m<=0]
        if not failed:continue
        board,ref=key.split('/')
        terms=[p for p in native[board]['parts'][ref]['pads']if p['pin']]
        mpn=lookup[key]
        spec=documents[mpn]
        assert len(terms)==spec['positions']
        assert len({tuple(p['drill'])for p in terms})==1
        x,y=terms[0]['drill']
        assert x==y
        a,b=spec['drill']
        types[spec['maker']]+=len(failed)
        checked[key]=dict(mpn=mpn,drill=x,within=a<=x<=b,flagged=failed,full_row=len(terms),
                          rigid_min_mm=min(q[2]for q in items),fit='hold')
    assert set(v['mpn']for v in checked.values())==set(documents)
    report=dict(sources=documents,positions=checked,flags=dict(types),pins=sum(types.values()),checked_rows=len(checked),
                confirmed_nominal=sum(len(v['flagged'])for v in checked.values()if v['within']),physical=0,release=False)
    print(len(checked),'headers',types,report['confirmed_nominal'],'match maker drilling information')
    src=json.dumps(report,sort_keys=True,indent=2)+'\n'
    fn=OUT/'drills.json'
    if sys.argv[1:]==['--save']:fn.write_text(src)
    assert fn.read_text()==src and all(v['within']for v in checked.values())
if __name__=='__main__':
    assert __debug__
    verify()
