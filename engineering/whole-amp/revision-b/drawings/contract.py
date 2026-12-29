"""Define electrical parts separately from sheet coordinates. Empty packages remain holds."""
from copy import deepcopy


class Contract:
    def __init__(self,old):
        self.source=deepcopy(old)
        self.parts=deepcopy(old)
        self.changes=[]

    def replace(self,ref,*,value=None,pins=None,package=None,device=None,why):
        current=self.parts[ref]
        if value is not None:current['value']=value
        if pins is not None:current['pins'].update({str(k):n for k,n in pins.items()})
        if package is not None:current['footprint']=package
        if device is not None:current['device']=device
        self.changes.append((ref,why))

    def drop(self,refs,why):
        for ref in refs.split():
            del self.parts[ref]
            self.changes.append((ref,why))

    def add(self,ref,value,device,nets,reason,package='',**props):
        assert ref not in self.parts and ref not in self.source,ref
        if isinstance(nets,str):
            pins={str(i+1):n if n!='-' else '' for i,n in enumerate(nets.split())}
        else:pins={str(k):v for k,v in nets.items()}
        self.parts[ref]=dict(value=value,device=device,pins=pins,footprint=package,**props)
        self.changes.append((ref,reason))

    def diff(self):
        items={}
        for ref in sorted(set(self.parts)|set(self.source)):
            a=self.source.get(ref)
            b=self.parts.get(ref)
            if a==b:continue
            reasons=[msg for r,msg in self.changes if r==ref]
            assert reasons,ref
            items[ref]=dict(old=a,new=b,reasons=reasons)
        return dict(edited=items,unassigned=sorted(r for r,p in self.parts.items() if not p['footprint']))
