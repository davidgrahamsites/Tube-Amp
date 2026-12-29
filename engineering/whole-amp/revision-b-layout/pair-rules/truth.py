"""Evaluate the serialized class checks, including which rule wins. Reject syntax beyond this factory."""
from pathlib import Path
from collections import Counter,defaultdict
from itertools import product
import json,sys,re
import numpy as np
import priority as p
H=p.HERE
E=p.E
P=p.L/'slot-review/power/PowerControl_B'
TERM=re.compile(r"\s*([AB]\.NetName == '[^']+'|[AB]\.existsOnLayer\('[FB]\.Cu'\)|\|\||&&|\(|\))")
RULE=re.compile(r'\(rule "([^"]+)" \(condition "([^"]+)"\) \(constraint (clearance|creepage) \(min ([\d.]+)mm\)\)\)')


def parse(text):
    pos=0
    tokens=[]
    while pos<len(text):
        token=TERM.match(text,pos)
        assert token,text[pos:pos+130]
        pos=token.end()
        tokens.append(token.group(1))
    tokens.append('stop')
    index=0
    def atom():
        nonlocal index
        t=tokens[index]
        index+=1
        if t=='(':
            branch=expr()
            assert tokens[index]==')'
            index+=1
            return branch
        assert t.startswith(('A.','B.'))
        return (t[0],t.split("'")[1],'NetName'in t)
    def expr(prec=1):
        nonlocal index
        node=atom()
        while (k:={'||':1,'&&':2}.get(tokens[index],0))>=prec:
            index+=1
            node=(k,node,expr(k+1))
        return node
    root=expr()
    assert index==len(tokens)-1
    return root


def mask(expr,names,layers):
    op,u,v=expr
    if op in ('A','B'):
        if v:
            assert u in names
            a=names==u
            return a[:,None] if op=='A'else a[None,:]
        return u[0]in layers[op=='B']
    x,y=(mask(z,names,layers)for z in (u,v))
    return np.logical_or(x,y)if op==1 else np.logical_and(x,y)


def solve(project,rules):
    original=project['net_settings']['netclass_patterns']
    assign={q['pattern']:q['netclass']for q in original}
    assert len(assign)==len(original) and not any(re.search(r'[*?]',v) for v in assign)
    assign['<no class>']='process'
    nets=np.array(list(assign))
    levels=list(assign.values())
    labels=sorted(set(levels))
    records=[(q.group(1),parse(q.group(2)),q.group(3),float(q.group(4)))
          for text in rules.splitlines()if (q:=RULE.fullmatch(text))]
    assert len(records)==rules.count('(constraint clearance ')+rules.count('(constraint creepage ')
    shape=(len(nets),)*2
    req={(a,b):p.spacing.pair(a,b)for a,b in product(labels,repeat=2)}
    lookup=lambda key:np.array([[req[u,v][key]for v in levels]for u in levels])
    air=lookup('air_mm')
    face=lookup('surface_mm')
    assert project['board']['design_settings']['rules']['min_clearance']==.25
    count=0
    bad=Counter()
    observed={}
    for la,lb in product(('', 'F','B','FB'),repeat=2):
        interior=np.full(shape,.25)
        surface=np.zeros(shape)
        for title,test,kind,value in records:
            select=mask(test,nets,(la,lb))
            arr=interior if kind=='clearance'else surface
            np.copyto(arr,value,where=select)
        common=bool(set(la)&set(lb))
        wanted=face if common else air
        actual=np.maximum(interior,surface)
        diff=(actual!=wanted)|(interior!=air)|((surface!=0)&(not common))
        np.fill_diagonal(diff,False)
        for i,j in zip(*np.where(diff)):
            bad[levels[i]+'/'+levels[j]]+=1
        count+=len(nets)*(len(nets)-1)
    return dict(assigned=len(original),with_default=len(nets),ordered_layers=16,comparisons=count,
        mismatch_count=sum(bad.values()),classes=sorted(labels),misses=dict(sorted(bad.items())),
        floors={a+'/'+b:dict(air_mm=req[a,b]['air_mm'],surface_mm=req[a,b]['surface_mm'])
            for a,b in req if a<=b},rule_count=len(records))


def run():
    rows={}
    for tag,base in p.TARGETS.items():
        path=base.with_suffix('.kicad_dru')
        cfg=base.with_suffix('.kicad_pro')
        pro=p.read(cfg)
        old=path.read_text()
        fixed,extra=p.apply(pro,old)
        info=p.read(E/(tag+'.json'))
        assert info['added']==extra and not info['violations']
        prior=solve(pro,old)
        after=solve(pro,fixed)
        assert not after['misses'],(tag,after['misses'])
        if tag=='power':
            path=P.with_suffix('.kicad_dru')
            cfg=P.with_suffix('.kicad_pro')
            final=path.read_text()
            project=p.read(cfg)
        else:final,project=fixed,pro
        trial=solve(project,final)
        assert not trial['misses'],trial['misses']
        out=E/base.with_suffix('.kicad_dru').name
        if '--check'not in sys.argv and not out.exists():out.write_text(final)
        assert out.read_text()==final
        rows[tag]=dict(original=prior,corrected=after,review=trial,added=extra,rules=p.sha(out),
            project=p.sha(cfg),prior_rules=p.sha(base.with_suffix('.kicad_dru')),receipt=p.sha(E/(tag+'.json')))
        print('truth.py',tag,prior['mismatch_count'],after['mismatch_count'],trial['comparisons'],trial['mismatch_count'],flush=True)
    doc=dict(results=rows,method=p.sha(Path(__file__)),priority=p.sha(Path(p.__file__)),**p.HOLD)
    target=E/'truth.json'
    if '--check'not in sys.argv and not target.exists():target.write_text(json.dumps(doc,allow_nan=False,indent=1)+'\n')
    assert doc==p.read(target)


if __name__=='__main__':
    assert __debug__
    run()
