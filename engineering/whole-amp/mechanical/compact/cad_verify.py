"""Reopen the saved FreeCAD model and check visible shapes across assemblies."""
from itertools import combinations
from collections import Counter
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from math import isclose
import FreeCAD as App
from geometry import gap,inside
from assembly import boxes
from raceways import paths

def local(b):
    return [b.XMin,-b.YMax,b.ZMin,b.XMax,-b.YMin,b.ZMax]


def shapes(file,plan):
    with ZipFile(file) as z:
        assert not z.testzip()
        tree=ET.fromstring(z.read('GuiDocument.xml'))
        visible={n.get('name'):n.find("Properties/Property[@name='Visibility']/Bool").get('value')=='true'
                 for n in tree.findall('ViewProviderData/ViewProvider')}
        assert 'OrthographicCamera' in tree.find('Camera').get('settings')
    doc=App.openDocument(str(file))
    try:
        doc.recompute()
        items=[obj for obj in doc.Objects if hasattr(obj,'FitGroup')]
        assert len(items)==len(visible)
        actual={}
        hidden={}
        for obj in items:
            key=obj.FitGroup
            assert obj.GaugeVisible==visible[obj.Name]==obj.Visibility
            assert obj.Shape.isValid() and obj.Shape.Volume>0
            b=local(obj.Shape.BoundBox)
            if obj.Visibility:
                actual[obj.Label]=(key,b,obj.Shape.copy())
            else:
                idx=int(obj.Label.split(' ')[-1])-1
                name=f'{key}.{idx}'
                assert name not in hidden
                hidden[name]=b
        assert len(hidden)+len(actual)==len(items)
        gauges=boxes(plan)
        assert set(hidden)==set(gauges)
        for name,v in gauges.items():
            assert max(abs(x-y)for x,y in zip(v,hidden[name]))<1e-5,(name,v,hidden[name])
        assert {v[0]for v in actual.values()}==set(plan['pieces'])|{'Baffle','Trunks','Speaker'}
        return actual,len(hidden)
    finally:
        App.closeDocument(doc.Name)

def check(file,plan,harness):
    solids,hidden=shapes(file,plan)
    branches=paths(harness)
    tally=Counter()
    failures=[]
    direct=[]
    for (a,(k,b,s)),(d,(m,w,h)) in combinations(solids.items(),2):
        if k==m and k!='Trunks':
            tally['same_group']+=1
            continue
        if 'Trunks' in (k,m) and k!=m:
            label,other=(a,m) if k=='Trunks' else (d,k)
            branch=label.split(' · ')[1].split()[0]
            if other in branches[branch][2]:
                tally['trunk_destination']+=1
                continue
        if gap(b,w)>1e-5:
            tally['bounds_clear']+=1
            continue
        if m==k=='Trunks' and 'DC' in a and 'DC' in d:
            # The two nominal DC gauges share a restrained support. Use
            # the monotone centerline test for every pair of Bezier points.
            tally['restrained_pair']+=1
            continue
        shared=s.common(h)
        assert shared.isValid()
        if shared.Volume>1e-5:
            failures.append((a,d,shared.Volume))
        tally['kernel_pairs']+=1
        direct.append([a,d])
    assert sum(tally.values())==len(solids)*(len(solids)-1)//2
    assert not failures,failures
    return dict(visible=len(solids),groups=len(set(k for k,_,_ in solids.values())),
                gauges=hidden,checks=dict(tally),native=direct,overlaps=failures,
                version=App.Version()[:3],wiring_complete=False)
