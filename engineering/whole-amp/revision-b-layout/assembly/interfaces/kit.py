"""Group the retained runs for a form board. Preserve undecided terminations and distinct return paths."""
from allocation import HERE,compute,table,save,E,json,sys,hashlib,csv,io,itertools
from contacts import audits
from collections import defaultdict,Counter
from copy import deepcopy

def batches(entries):
    sizes={}
    for n in (1,5,10,20):
        marks=set()
        for unit in range(1,n+1):
            for line in entries:
                for letter in 'AB':
                    tag=f"{unit:02}-{line['id']}-{letter}"
                    assert tag not in marks and len(tag)<=14
                    marks.add(tag)
        assert len(marks)==2*n*len(entries)
        sizes[n]=dict(paths=n*len(entries),conductors=sum(r['cores']for r in entries)*n,marks=len(marks),
                      mark_hash=hashlib.sha256(('\n'.join(sorted(marks))+'\n').encode()).hexdigest())
    return sizes

def plan(ports,groups,rows):
    allpaths={r['path']:r for r in rows if r['kind'] in ('bond','harness')}
    sections=[];entries=[];known=set();ends=defaultdict(list)
    for v in ports['ports']:
        if v['state']in('keep','add'):
            p,=v['path']; ends[p].append(v['port']+' '+v['net'])
    for v in ports['carrier']:
        if v['path']=='t05low':ends[v['path']].append(v['port']+' '+v['net'])
    for g in groups:
        sec=g['kit']+'.'+g['part']
        paths=g['paths'].split();items=[]
        for no,path in enumerate(paths,1):
            assert path not in known
            known.add(path)
            r=allpaths[path];assert r['id']==g['kit']
            code=sec+str(no)
            assert not ends[path]or r['cores']==len(ends[path]),(path,r['cores'],ends[path])
            first='Panel J902' if path=='wetpot' else r['start']
            row=dict(id=code,path=path,cores=r['cores'],start=first,end=r['end'],pins=ends[path],cut=False)
            items.append(row);entries.append(row)
        sections.append(dict(section=sec,kit=g['kit'],caption=g['caption'],practice=g['practice'],entries=items))
    assert known==set(allpaths)and len(sections)==len(set(t['section']for t in sections))==41
    assert len(entries)==74 and sum(t['cores']for t in entries)==133
    assert len({t['id']for t in entries})==len(entries)
    return sections,entries

def pairs(ports):
    results={}
    for key,stage in ports['stages'].items():
        groups=defaultdict(list)
        for site in stage:groups[ports['mates'][site]].append(site)
        risks=list(itertools.chain.from_iterable(itertools.combinations(sites,2)for sites in groups.values()))
        assert len(risks)==dict(original=146,panel=116,goal=12)[key],(key,len(risks))
        results[key]=dict(sites=len(stage),groups={k:v for k,v in groups.items()if len(v)>1},pairs=risks)
    return results

def printlist(sections):
    output=io.StringIO()
    w=csv.writer(output,lineterminator='\n')
    w.writerow(['status','group','branch','path','end_a_tag','end_a','end_b_tag','end_b','cores','known_board_pins_only','check'])
    for s in sections:
        for r in s['entries']:
            t='NN-'+r['id']
            w.writerow(['STUDY ONLY. NO CUT OR CONNECTION.',s['section'],s['caption'],r['path'],t+'-A',r['start'],t+'-B',r['end'],r['cores'],' | '.join(r['pins'])or 'HOLD',s['practice']])
    return output.getvalue()

def check():
    info,rows=compute()
    save(info,rows,False)
    data=audits(rows)
    groups=table(HERE/'groups.tsv','\t')
    risks=pairs(data)
    sections,entries=plan(data,groups,rows)
    examples=batches(entries)
    tests={}
    for key in ['missing','duplicate','incorrect_group','incorrect_path','missing_pin','extra_pin','empty_contact','mate_change']:
        g=deepcopy(groups);p=deepcopy(data)
        if key=='missing':g.pop()
        if key=='duplicate':g.append(g[-1])
        if key=='incorrect_group':g[0]['kit']='H09'
        if key=='incorrect_path':g[-1]['paths']='pot1'
        if key=='missing_pin':p['ports'].remove(next(v for v in p['ports']if v['port']=='J1008.1'))
        if key=='extra_pin':p['ports'].append(next(v for v in p['ports']if v['port']=='J902.1'))
        if key=='empty_contact':next(v for v in p['ports']if v['port']=='J1107.2')['state']='keep'
        if key=='mate_change':p['mates']['J1107']='XHP-3'
        try:
            plan(p,g,rows);pairs(p)
        except (AssertionError,KeyError,ValueError):
            tests[key]=True
        else:raise ValueError(key)
    return dict(sections=sections,sites=data,risks=risks,batches=examples,negative_tests=tests,
                notes='NN means unit number. Tags identify paths. No length or final terminal is assigned. A and B indicate drawing ends only. Bonds stay separate.',
                accepted=False,cut=False,physical=False)

if __name__=='__main__':
    assert __debug__
    q=check()
    files={'harness.json':json.dumps(q,indent=1,ensure_ascii=False)+'\n','harness.csv':printlist(q['sections'])}
    for name,content in files.items():
        if sys.argv[1:]==['--save']:(E/name).write_text(content)
        assert (E/name).read_text()==content
    print(q['sites']['counts'],q['risks']['goal']['groups'],q['batches'][20]['marks'])
