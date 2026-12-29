"""Match the retained KiCad data, Chinese order codes and mechanical sources."""
from pathlib import Path
import json,sys,collections,hashlib
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[4]
BASE=HERE.parent
E=BASE/'evidence'
def read(key,root=E):return json.loads((root/(key+'.json')).read_bytes())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def canonical(source):
    if 'file'in source:
        file=PROJECT/source['file']
        assert file.exists(),file
        if 'sha256'in source:assert sha(file)==source['sha256'],file
    else:assert 'url'in source or 'path'in source
    return source

def map_chips(parts,lib):
    result={}
    for pn,q in read('chip_sizes',HERE).items():
        src=lib[q['source']]
        spec=q['spec']
        if 'link'in q:src=dict(url=q['link'],mode='Manufacturer dimensions')
        else:src=dict(src)
        if q['page']:src['url']=src['url'].split('#')[0]+'#page='+str(q['page'])
        result[pn]=dict(source=canonical(src),class_name='Family code'if q.get('basis')=='family'else'Body dimensions',
                        mm=[spec[k][0]for k in 'LWT'],tolerance=[spec[k][1]for k in 'LWT'],
                        baseline=q['baseline'],updated=q['upgrade'],additional=q.get('additional',''))
    assert set(result)<=parts
    return result

def case_table(stat,docs):
    records={}
    stock=stat['stock']
    for key,case in read('case_sizes',HERE).items():
        style=case['style']
        x,y,z=case['body']
        if style in ('metal','oxide','rectifier','zener'):
            z+=case['stand']+2.50
        elif style in ('poly','crimped'):
            z+=case['stand']+2.60
        elif style=='cutfilm':
            z+=4
        envelope=[case['span'],y,round(z,5)]
        for part in case['documents']:
            choices={q['library'] for q in stock.values() if q['pn']==part}
            assert len(choices)==1 and part not in records,part
            bb=stat['geometry'][choices.pop()]['bounds']
            baseline=[round(b-a,5)for a,b in zip(bb,bb[3:])]
            source=canonical(docs['case/'+part])
            records[part]=dict(source=source,case=key,basis=case['basis'],style=style,
                               body=case['body'],mm=envelope,baseline=baseline,updated=True,
                               class_name='Formed package',note=case['note'])
    assert len(records)==41
    return records

def lookup():
    stat=read('stock',HERE)
    parts={r['pn']for r in stat['stock'].values()}
    assert len(parts)==124
    sources=read('receipts',HERE)
    docs=read('models')['sources']
    holes=read('drills')['sources']
    rows=map_chips(parts,sources)
    extras=case_table(stat,docs)
    assert not set(rows).intersection(extras)
    rows.update(extras)
    for pn in sorted(parts-set(rows)):
        rows[pn]=dict(source=canonical(holes[pn]),class_name='Connector drill drawing')
    assert set(rows)==parts
    return rows

def compare():
    read_cache=read('clearance')
    m=read('models');q=lookup();stock=read('stock',HERE)['stock']
    places={a['board']+'/'+a['ref']:a for a in m['places']}
    actual=collections.Counter();changes=[];dims={};formed={};form_changes=[]
    for key,v in stock.items():
        r=places[key]
        assert v['pn']==r['mpn']
        specs=q[r['mpn']]
        actual[specs['class_name']]+=1
        if 'mm'in specs:
            if specs['updated']:
                assert r['kind']=='upgrade'
                model=m['models'][r['key']]
                box=model['bounds']
                if 'case'in specs:
                    assert specs['case']==r['key'] and 'case/'+r['mpn'] in model['source']
                    assert model['basis']==specs['basis']
                    form_changes.append(key)
                else:
                    assert 'chip/'+r['mpn'] in model['source']
                    changes.append(key)
            else:
                assert r['kind']=='library'
                box=read_cache['library'][v['library']]['bounds']
            actual_dims=[round(x-y,5)for x,y in zip(box[3:],box)]
            assert actual_dims==specs['mm'],(key,specs,actual_dims)
            if 'case'in specs:formed[key]=actual_dims
            else:dims[key]=actual_dims
    assert len(stock)==sum(actual.values())==401
    assert len(changes)==114 and len(dims)==275
    assert len(formed)==len(form_changes)==83
    assert len(dims)+len(formed)+actual['Connector drill drawing']==401
    out=dict(families=q,formed=formed,case_changes=sorted(form_changes),changed=sorted(changes),measured=dims,category=actual,inputs={str(k.relative_to(BASE)):sha(k)for k in
             [HERE/'receipts.json',HERE/'chip_sizes.json',HERE/'case_sizes.json',HERE/'stock.json',E/'drawings.json',E/'models.json',E/'clearance.json']},
             scope='Compare nominal chip sizes and full formed STEP dimensions, including terminals. Distinguish maximum body limits from nominal feet and assumed bend profiles. This check does not establish electrical or physical acceptance.',
             hardware=False,release=False)
    return out
if __name__=='__main__':
    assert __debug__
    out=compare()
    file=E/'dimensions.json';s=json.dumps(out,indent=1,sort_keys=True,ensure_ascii=False)+'\n'
    if sys.argv[1:]==['--save']:file.write_text(s)
    assert file.read_text()==s
    print('Part numbers, chip changes, measured chips, formed positions and categories',len(out['families']),len(out['changed']),len(out['measured']),len(out['formed']),out['category'])
