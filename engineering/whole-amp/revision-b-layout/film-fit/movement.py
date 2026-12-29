"""Publish the exact pin moves from the native UUID map. Update only the marked HTML table."""
import csv,io,sys
from html import escape
from math import dist
from trial import V,E,BOARD,read,sha,L
from receipts import INITIAL
from place import placements

def materialize():
    d=read(E/'identity.json')
    assert d['candidate']==sha(L/'film-review'/BOARD)!=INITIAL
    assert set(d['moves'])==set(placements())
    fp=[]
    buffer=io.StringIO()
    writer=csv.writer(buffer,lineterminator='\n')
    writer.writerow(['Reference','Pin or slot','Net','Old X mm','Old Y mm','New X mm','New Y mm','Delta X mm',
                     'Delta Y mm','Move mm','Old angle deg','New angle deg','KiCad land UUID'])
    sites=[]
    for ref,row in sorted(d['moves'].items()):
        x,y,a=row['from']
        u,v,b=row['to']
        assert placements()[ref]==(u,v,b)
        fp.append(f'<tr><td>{escape(ref)}</td><td>{x}, {y}</td><td>{u}, {v}</td><td>{a}°</td><td>{b}°</td></tr>')
        for key,values in zip(row['land_ids'],row['pads'],strict=True):
            pin,net,x0,y0,x1,y1=values
            sites.append(key)
            assert dist((x0,y0),(x1,y1))>0
            writer.writerow([ref,pin or 'slot',net,*[f'{q:.6f}'for q in (x0,y0,x1,y1,x1-x0,y1-y0,dist((x0,y0),(x1,y1)))],a,b,key])
    assert len(set(sites))==len(sites)==d['moved_lands']+d['moved_openings']==151
    assert len(fp)==56
    file=V/'index.html'
    head,rest=file.read_text().split('<!-- native-moves -->')
    before,tail=rest.split('<!-- end-native-moves -->')
    return {E/'moves.csv':buffer.getvalue(),file:head+'<!-- native-moves -->\n'+'\n'.join(fp)+'\n<!-- end-native-moves -->'+tail}

if __name__=='__main__':
    assert sys.argv[1:] in (['--write'],['--check'])
    for path,body in materialize().items():
        if sys.argv[1]=='--write':path.write_text(body)
        assert path.read_text()==body
        print('movement.py',path.name,len(body))

