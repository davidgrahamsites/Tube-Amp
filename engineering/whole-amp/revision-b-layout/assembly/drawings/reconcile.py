"""Associate each B1 use with its design position. Keep changed and shared parts explicit."""
from pathlib import Path
import csv,io,json,sys,collections
from hashlib import sha256
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
E=BASE/'evidence'
CAB=BASE.parents[1]/'mechanical/compact/evidence'
USES=BASE.parent/'build-review/evidence/uses.csv'
BOARDS={'Main':'main','PowerControl':'power','Reverb':'reverb','Power':'power','reverb':'reverb'}
PARTS={
    'R76MR42204040J':'C151','CL1130A':'CL1130','CL1160A':'CL1160','TR100FBE4R70':'TR100',
    'TR35FDE2R70':'R234','CL1200':'CL1200','0033.4032':'S3','FB15ANEP4-FA':'SW',
    'NMJ6HCD2':'EXP','MAKP0437S':'KNOB','MFR50SFTE52-1K5':'GRID','MF0207FTE52-100R':'MID',
    'LGY1C473MELC45':'HD','THM 15-2412WI':'CONV','ALS31A473KE040':'C1','372JX':'T1',
    'VPT30-3330':'AUX','1650HA':'OT','6100.3300':'IEC','0031.2308':'FUL','0031.2323':'FUL'}
def read(fn):return json.loads(fn.read_bytes())
def sha(fn):return sha256(fn.read_bytes()).hexdigest()
def design(k):
    t=(E/(k+'.js')).read_text().split(',',1)[1].rstrip(')\n;')
    return json.loads(t)['design']['parts']
def entry(row,boards,chassis):
    mode=row['treatment'];part=row['mpn'];ref=row['ref']
    kind='Board';board='loose';key=None
    if mode=='Board position':
        board=BOARDS[row['group']];key=ref
        assert boards[board][ref]['mpn']==part
    elif mode=='Socket on board':
        board=BOARDS[row['groups'][0]];key=ref;kind='Shared IC model'
        assert part in boards[board][ref]['file']
    elif mode=='Plug allowance':
        key,=[k for k,s in chassis.items()if s['name']==part and ref in s['uses']]
        kind='Crimp contact'if row['group']=='Contact'else'Plug'
        assert (chassis[key]['style']=='crimp')==(kind=='Crimp contact')
    elif mode=='Control group':
        if ref.startswith('RV'):
            key=ref;board='panel';kind='Panel change'
            assert part.startswith('RV24AF-10-')and boards[board][key]['mpn'].startswith('RV24AF-40')
            assert part.split('-')[-2]in boards[board][key]['mpn'],ref
        elif ref=='Wet header':
            key='J902';board='panel';kind='Header change'
            assert 'B3B-PH' in part and 'S3B-PH' in boards[board][key]['mpn']
        else:
            key,=[k for k,s in chassis.items()if s['name']==part and 'J902'in s['uses']]
            kind='Panel plug or contact'
    elif mode=='Socket space':
        key={'VTB9-ST-2':'V12','VTB8-ST':'V56'}[part];kind='Shared tube model'
        assert ref in chassis[key]['uses']and part in chassis[key]['name']
    elif mode=='Leave board space empty':
        assert part=='CPF3220R00FKEE6'and boards['reverb']['R605']['kind']=='land'
        key='R605';kind='External part'
    elif mode=='Use LRS-75-24 trial instead':
        assert part=='LRS-50-24'and 'LRS-75-24'in chassis['LRS']['name']
        key='LRS';kind='Supply change'
    elif mode=='Retainers only':
        assert part=='EL34R-47MM'and chassis['CLIP']['display_only']
        key='CLIP';kind='Photo study'
    else:
        assert mode=='Off board'
        key=PARTS[part];kind='Chassis study'
    if board=='loose':
        record=chassis[key];name=record['name'];basis=record['basis']
        direct='view/hardware.html#'+key
    else:
        record=boards[board][key];name=record['mpn'];basis=record['kind']
        if mode=='Socket on board':name=part+' + '+name
        assert record['kind']!='land' and record['height']>0
        direct='view/index.html#'+board+'/'+key
    before={'Panel change':'RV10','Supply change':'LRS50','Header change':'B3B'}.get(kind)
    if before:
        prior=chassis[before]
        assert prior['prior']
        if before=='RV10':assert ref in prior['uses'] and part.startswith('RV24AF-10-15R1-')
        else:assert part in prior['name']
    return dict(earlier_view='view/hardware.html#'+before if before else '',reason=kind,model=board+'-'+key,study_name=name,basis=basis,review=direct,
                detail='packages.html#'+board+'-'+key)
def reconcile():
    reg=read(CAB/'uses.json')
    assert sha(USES)==reg['sha256']
    with USES.open(encoding='utf-8-sig',newline='')as f:
        lines=list(csv.DictReader(f))
    assert len(lines)==len(reg['rows'])==573
    boards={k:design(k)for k in ('main','power','reverb','panel')}
    chassis=read(E/'chassis.json')['parts']
    out=[]
    for i,(old,row)in enumerate(zip(lines,reg['rows']),1):
        keep={k:row[k]for k in ('group','ref','mpn','pcs','scope')}
        assert all(old[k]==v for k,v in keep.items()),(i,keep)
        out.append(dict(number=i,**keep,**entry(row,boards,chassis)))
    counts=collections.Counter(v['reason']for v in out)
    assert counts=={'Board':433,'Plug':57,'Crimp contact':29,'Shared IC model':8,'Shared tube model':6,
                    'External part':1,'Panel change':10,'Header change':1,'Supply change':1,
                    'Panel plug or contact':2,'Chassis study':24,'Photo study':1},counts
    distinct={x['model']for x in out}
    changed=[v['number']for v in out if v['reason'].endswith('change')]
    earlier=[v['earlier_view'] for v in out if v['earlier_view']]
    assert len(changed)==len(earlier)==12 and len(set(earlier))==3
    assert not set(earlier)&{v['review']for v in out}
    paths=[E/(v+'.js')for v in boards]+[E/'chassis.json',CAB/'uses.json',USES]
    summary=dict(additional_prior_views=len(set(earlier)),rows=len(out),distinct_views=len(distinct),counts=counts,changes=changed,
                 input_sha={p.name:sha(p)for p in paths},count_unit='Prior B1 use row. A view can cover several rows.',
                 limits='T05 has a separate board inventory. No release, fit or procurement credit. Check individual drawing grades.',
                 physical=False,release=False)
    return summary,out
def write(flag):
    sums,items=reconcile()
    csvfile=io.StringIO()
    writer=csv.DictWriter(csvfile,fieldnames=items[0],lineterminator='\n')
    writer.writeheader();writer.writerows(items)
    for path,value in [('use_links.csv',csvfile.getvalue()),('use_check.json',json.dumps(sums,ensure_ascii=False,sort_keys=True,indent=1)+'\n')]:
        fn=E/path
        if flag:fn.write_text(value)
        assert fn.read_text()==value
    print(sums['rows'],sums['distinct_views'],sums['counts'])
if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--save'])
    write('--save' in sys.argv)
