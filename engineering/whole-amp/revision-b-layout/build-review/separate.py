"""Keep the separate K trial out of the fitted B1 price comparison."""
from reconcile import *
def report(check):
    root=L.parent/'return-carrier/revision-k'
    seal=read(root/'evidence/seal.json')
    assert seal['revision']=='T05-K' and seal['hold']and not seal['release']
    assert all(digest(root/'board'/n)==h for n,h in seal['files'].items())
    p=root/'evidence/identity.json'
    assert digest(p)==seal['evidence'][p.name]
    rows=read(p)['components']
    lines=[]
    for r,item in sorted(rows.items()):
        fields=item['fields']
        assert bool(fields['Trial part'])==bool(fields['China code'])== (not item['pad_only'])
        lines.append(dict(ref=r,value=item['value'],mpn=fields['Trial part'],code=fields['China code'],
            footprint=item['footprint'],status='Pad only' if item['pad_only']else 'K trial only',note=fields['Carrier note'],release=0))
    put('K-only.csv',lines,check)
    print(len(rows),len({r['mpn']for r in lines if r['mpn']}),'K trial identities',sum(q['pad_only']for q in rows.values()),'pad positions')
if __name__=='__main__':report('--check'in sys.argv)
