"""Compare the local audio rail before and after changing copper. Hold both regulator currents fixed."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
SOURCE=L/'series-load/evidence'
sys.path.insert(0,str(L/'series-load'))
from feed_limits import sha,read,HOLD


def run(key,verify):
    values={'pilot':'local-rails','35':'local-35','39':'local-39'}
    file=SOURCE/(values[key]+'.json')
    old=SOURCE/'local-paths.json'
    board=E/'paths.json'
    left,right=map(read,(old,board))
    assert right['prior']==left['boards']['direct'] and right['changed']==['+15V']
    assert read(E/'trace.json')['pcb_hash']==right['pcb_hash'] and sha(E/'paths.npz')==right['table']
    assert all(sha(L/k)==v for k,v in right['inputs'].items())
    base=left['series']['+15V']
    trial=right['branches']['+15V']
    new,=trial['paths']
    assert (new['source'],new['sink'])==(base['source'],base['sink'])==('U6.3','J1102.1')
    assert new['nominal']['mohm']<base['results']['nominal']['mohm']
    ro,rn=[a['reduced']['mohm']*.001 for a in (base['results'],new)]
    assert 0<rn<ro and abs(rn-right['foil']['+15V']['mohm']*.001)<1.e-9
    assert trial['cell_mm']==base['grid_mm'] and trial['amp']==.1 and trial['budget_mohm']==500.
    request=read(file)
    assert all(sha(L.parent/k)==v for k,v in request['inputs'].items())
    limit=left['limits']['+15V']['target_mV']/1000
    assert limit==.050
    items=[]
    for x in request['rows']:
        pos,neg=[x['audio'][a]for a in ('+15V','-15V')]
        u,v=pos['current_A'],neg['current_A']
        assert abs(pos['line_ohm']-ro)<1.e-9
        row=dict(index=x['index'],increment_mA=x['extra_mA'],valid=x['source_valid'],key=x['digest'],
            positive_A=u,negative_A=v,prior_W=u*u*ro,after_W=u*u*rn,change_W=u*u*(rn-ro))
        for name,r in [('normal',.01),('joint',.05)]:
            header=(u*u+v*v+(u+v)**2)*r
            joint=(2*u+v)*r
            prior=joint+u*ro
            after=joint+u*rn
            assert abs(pos[name]['drop_V']-prior)<1.e-9
            assert abs(header-pos[name]['header_W'])<1.e-9 and pos[name]['header_W']==neg[name]['header_W']
            assert abs((prior-after)*u+row['change_W'])<1.e-10
            row[name]=dict(prior_V=prior,after_V=after,prior_margin_V=limit-prior,margin_V=limit-after,
                 header_W=header,contact_V=joint)
        items.append(row)
    valid=[q for q in items if q['valid']]
    result={k:dict(before_over=sum(x[k]['prior_margin_V']<0 for x in valid),after_over=sum(x[k]['margin_V']<0 for x in valid),
            highest_before_V=max(x[k]['prior_V']for x in valid),highest_after_V=max(x[k]['after_V'] for x in valid),
            low_margin_V=min(q[k]['margin_V']for q in valid))for k in ('normal','joint')}
    summary=dict(prior_mohm=ro*1000,revised_mohm=rn*1000,percent_lower=100*(1-rn/ro),total=len(items),
        valid=len(valid),prior_W=max(x['prior_W']for x in valid),after_W=max(x['after_W']for x in valid),**result)
    files=[old,board,file,E/'trace.json',Path(__file__)]
    doc=dict(inputs={str(f.relative_to(L)):sha(f)for f in files},summary=summary,rows=items,
             method='Use the same full audio output and summed return for both designs. The 50 mV comparison covers one rail and one pair of modeled contacts. Keep the existing 16 V input and winding limits unchanged.',**HOLD)
    dst=E/('rail-'+key+'.json')
    if verify:assert read(dst)==doc
    else:dst.write_text(json.dumps(doc,allow_nan=False,sort_keys=True,separators=(',',':'))+'\n')
    print('audio_drop.py',key,summary,flush=True)


if __name__=='__main__':
    assert __debug__
    for key in sys.argv[2:]:
        if key!='--check':run(key,'--check'in sys.argv)
