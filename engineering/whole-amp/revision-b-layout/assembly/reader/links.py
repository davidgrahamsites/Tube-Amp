"""Check local reader links, fragment resolution and alignment with the saved browser receipts."""
from collections import Counter
from html.parser import HTMLParser
from urllib.parse import urlsplit,unquote
from functools import lru_cache
from hashlib import sha256
import sys,json
from catalog import BASE,E,collect,read

class Page(HTMLParser):
    def __init__(self,path):
        super().__init__()
        self.ids=[];self.refs=[]
        self.feed(path.read_text())
        self.close()
    def handle_starttag(self,tag,attrs):
        for name,value in attrs:
            if value and name=='id':self.ids.append(value)
            if value and name in ('src','href','poster'):self.refs.append(value)

@lru_cache(None)
def page(path):return Page(path)

def inspect():
    issues=set();targets=set();sources=set()
    totals=Counter()
    def target(file,ref):
        z=urlsplit(ref)
        if z.scheme in ['http','https','data','mailto']:
            if z.scheme.startswith('http'):sources.add(ref)
            return
        if z.scheme:issues.add(('scheme',ref));return
        dest=(file.parent/unquote(z.path)).resolve()if z.path else file
        if not dest.is_file():
            issues.add(('file',ref,file.name));return
        if z.fragment and dest.suffix=='.html'and unquote(z.fragment)not in page(dest).ids:
            issues.add(('fragment',ref,file.name))
        totals['local_references']+=1
        targets.add(dest)
    for file in sorted([*BASE.glob('*.html'),*(BASE/'view').glob('*.html'),BASE.parents[3]/'sources/gerberfiles/index.html']):
        h=page(file)
        for k,n in Counter(h.ids).items():
            if n>1:issues.add(('duplicate',file.name,k))
        for ref in h.refs:target(file,ref)
        totals['pages']+=1
    lookup=BASE/'packages.html'
    docs=collect()
    for row in docs['rows']:
        target(lookup,row['view'])
        if row['step']:target(lookup,row['step'])
        for src,digest in row['src']:target(lookup,src)
        if row['also'] and row['ref'].startswith('J'):target(lookup,'harness.html#'+row['ref'])
        totals['part_records']+=1
    for ref in read('poses')['rows']:
        target(BASE/'view/index.html','../harness.html#'+ref)
    receipt=read('plug_views')
    for key,path in [('viewer',E/'viewer.js'),('engine',E/'three.js'),('poses',E/'poses.js'),('parts',E/'hardware.js')]:
        assert sha256(path.read_bytes()).hexdigest()==receipt[key],key
    assert len(receipt['results'])==58 and receipt['maximum_error_mm']<=.04
    assert set(read('hardware_checks'))==set(read('chassis')['parts'])==set(read('mesh')['triangles'])
    for name,digest in read('reader_checks')['hashes'].items():
        assert sha256((BASE/name).read_bytes()).hexdigest()==digest,name
    totals.update(local_files=len(targets),external_addresses=len(sources))
    print(totals,'Broken',len(issues))
    for i in sorted(issues)[:25]:print(i)
    assert not issues
    return dict(counts=totals,missing=0,physical=False,
      scope='Local reader URLs, component links and named targets. Check current reader, plug and hardware receipts. No test of third-party availability or contact fit.')
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--save'])
    f=E/'links.json';content=json.dumps(inspect(),sort_keys=True,indent=1)+'\n'
    if '--save'in sys.argv:f.write_text(content)
    assert f.read_text()==content
