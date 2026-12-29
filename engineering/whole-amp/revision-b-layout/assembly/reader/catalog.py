"""Join a KiCad position or a loose part to its model, sources and local viewer."""
from pathlib import Path
import json, re, os, hashlib, collections
BASE=Path(__file__).resolve().parents[1]
E=BASE/'evidence'
PROJECT=BASE.parents[3]
BOARD={'direct':'Main P1','panel':'Panel P1','power':'Power P1','reverb':'Reverb B','return':'T05 return','main':'Original Main','loose':'Chassis & harness'}
TYPE={'upgrade':'Revised shape','added':'Project shape','land':'Board feature','library':'Library shape','trial':'Trial part'}
def read(name,folder=E):
    return json.loads((folder/(name+'.json')).read_bytes())
def parts(board):
    data=(E/(board+'.js')).read_text().split(',',1)[1].rstrip(')\n;')
    return json.loads(data)['design']['parts']
def relative(path):
    assert path.exists(),path
    return os.path.relpath(path,BASE)
def track(s,page=1):
    page=s.get('page',page)
    if 'url' in s:
        url=s['url']
        if page>1 and '#' not in url and '.pdf' in url.lower():url+='#page='+str(page)
    elif 'file' in s:url=relative(PROJECT/s['file'])+('#page='+str(page) if page>1 else '')
    else:url=relative((BASE/'view'/s['path']).resolve())
    return [url,s.get('sha256','')]
def natural(x):
    return [int(p)if p.isdigit()else p for p in re.split(r'(\d+)',x)]
def display_mm(row):
    return ' × '.join(f'{n:g}' for n in row)+' mm'
def attachments():
    parts=read('chassis')['parts']
    plugs={u:k for k,p in parts.items() if 'seated' in p for u in p['uses']}
    term={u:k for k,p in parts.items() if p['style']=='crimp' for u in p['uses']}
    h=read('harness')['sites']['mates']
    assert {u:parts[k]['name'] for u,k in plugs.items()}==h
    return {u:[k]+([term[u]] if u in term else [])for u,k in plugs.items()}
def panel_sources(ref,files):
    if ref in ('J901','J1090'):return [track(files[k]) for k in ('020','edacfam')]
    if ref=='J902':return [['https://www.jst-mfg.com/product/pdf/eng/ePH.pdf#page=3','']]
    a=track(files['alpha104']);a[0]+='#page=3'
    return [a]
def board_row(board,ref,p,cases,families,files,mates):
    mpn=p['mpn']
    fam=families.get(mpn)
    desc=p['note'];dims='';before='';tol=[]
    model=cases['models'].get(p['key'])
    if board=='panel' or ref=='J1090':
        src=panel_sources(ref,files)
        basis='Side entry' if ref=='J902' else 'Trial interface'
    elif p['kind']=='land':
        src=[];basis='External part' if ref=='R605' else 'Board feature'
    elif fam and ('case' not in fam or p['key']==fam['case']):
        basis=fam['class_name'];src=[track(fam['source'])]
        if 'mm'in fam:
            dims=display_mm(fam['mm']);tol=fam.get('tolerance',[])
            if 'case'in fam:
                basis='Formed package'
                desc=fam['note'].strip()
                if mpn=='AO3400A':src.append(track(read('receipts',BASE/'drawings')['AO']))
                if fam['style']in ('wing','striped','SOT223'):
                    desc+=' The molded width, length and seated height in the model are '+display_mm(fam['body'])+'.'
            if fam.get('additional'):desc+=' '+fam['additional']
            if fam['updated']:before=display_mm(fam['baseline'])
    else:
        assert model,(board,ref,p)
        src=[track(cases['sources'][k])for k in model['source']]
        basis={'limit':'Case limit','family':'Family drawing','trial':'Trial body','nominal':'Nominal case','reserve':'Space only'}.get(p['grade'],p['grade'].capitalize())
    if board=='power'and ref in ['U301','JC031']:
        desc+=' Check the 0.375 mm trial gap between JC031 and U301. Include mold flash, placement tolerance and the actual latch.'
    if board in ('main','direct')and ref=='C150':
        desc='Hold. The formed lead needs at least 7.8013 mm. The drawing guarantees 7 mm. The 4.57 mm gap at the body falls below both project spacing targets. Do not use this footprint for fabrication.'
    if board=='power' and ref in ('U5','U7','Q201'):
        desc+=' P1 changes this hole from 1.10 to 1.35 mm. Verify the finished hole, tab and ring on a sample.'
    if basis=='Family code':desc+=' The thickness follows the series code. Confirm the exact ordering suffix and tolerance.'
    if p['kind']=='land'and ref=='R605':desc+=' See loose part R605 for the external body.'
    if ref=='J1109':desc+=' Use the full plug projection in the service check.'
    links=mates.get(ref,[])if board!='return'else[]
    if ref=='R605' and board=='reverb':links=['R605']
    if p['kind']!='land':assert src,(board,ref)
    return dict(id=board+'-'+ref,board=board,ref=ref,part=mpn or p['value'],role=p['value'],name=p['package'],
                kind=TYPE[p['kind']],basis=basis,note=desc,mm=dims,before=before,tol=tol,src=src,also=links,
                detail=['Back'if p['rear']else'Front',p['legend'][1],p['xy'],p['height']],
                step=relative(BASE/'packages'/p['file'])if p['file']else'',view='view/index.html#'+board+'/'+ref)
def loose_rows():
    docs=read('receipts',BASE/'drawings')
    c=read('chassis')['parts']
    for k,s in c.items():
        draws=[s['drawing']]+s.get('more',[])
        sources=[track(docs[t],s['page'] if i==0 else 1)for i,t in enumerate(draws)]
        yield dict(id='loose-'+k,board='loose',ref='LUG' if k=='RV10'else k,part=s['name'],role=s['role'],name=' · '.join(s['uses']),
                   kind='Housing' if 'seated'in s else 'Contact'if s['style']=='crimp'else 'Chassis part',
                   basis=s['basis'],mm=display_mm(s['size']),before='',tol=[],src=sources,note=s['note'],
                   detail=[s['datum'],s['solids']],also=[],step=relative(BASE/'offboard'/s['step']),view='view/hardware.html#'+k)
def collect():
    cases=read('models');families=read('dimensions')['families']
    files=read('drawings')['files'];mates=attachments();rows=[]
    for board in BOARD:
        if board=='loose':continue
        pp=parts(board)
        rows.extend(board_row(board,r,pp[r],cases,families,files,mates)for r in sorted(pp,key=natural))
    rows.extend(loose_rows())
    assert len({v['id']for v in rows})==len(rows)==740+132+12+len(read('chassis')['parts']),len(rows)
    return dict(boards=BOARD,rows=rows)
if __name__=='__main__':
    result=collect()
    print(len(result['rows']),collections.Counter(r['basis']for r in result['rows']))
