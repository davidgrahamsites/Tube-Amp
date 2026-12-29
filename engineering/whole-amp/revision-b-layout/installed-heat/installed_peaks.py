"""Compare physical pad and board temperatures. Keep the C26 case limit separate."""
from pathlib import Path
from hashlib import sha256
import sys,json
HERE=Path(__file__).resolve().parent
L=HERE.parent
C26=L.parents[1]/'circuit-workflow/evidence/c26-screen.json'
OUT=HERE/'evidence/installed-peaks.json'
SETS=('mated','film','audio')
NAMES=dict(main='Main_B',power='PowerControl_B',reverb='Reverb_B')
HOLD=dict(release=False,hardware_verified=False,operation_authorized=False)
def sha(path):return sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text())


def identity(name):
    files={}
    for k,v in NAMES.items():
        source=name if k=='power'else 'mated'
        f=L/(source+'-review')/k/(v+'.kicad_pcb')
        files[k]=sha(f)
    return files


def extract(root,name):
    board=identity(name)
    rows={}
    for f in sorted((root/name).glob('case-*.json')):
        a=read(f)
        assert a['boards']==board and all(a[k]==v for k,v in HOLD.items())
        assert a['fields_hash']==sha(f.with_suffix('.npz'))
        r=a['result']
        mode,h,tag,state=(a[k] for k in ['mode','step_mm','signal','state'])
        assert f.name==f'case-{mode}-{h:g}-{tag}-{state}.json'
        assert r['condition']['air']==70 and abs(r['conservation_error_W'])<1.e-6
        assert all(len(r['board'][k]['layers'])==n for k,n in zip(NAMES,(6,8,4),strict=True))
        peaks={k:r['board'][k]['peak_C']for k in NAMES}
        pads={k:r['land_C'][k]['peak_C']for k in ('C26','C29','C30')}
        assert all(69.999<z<=peaks['power']+1.e-6 for z in pads.values())
        assert f.name not in rows
        rows[f.name]=dict(tag=tag,mode=mode,mm=h,state=state,peaks=peaks|pads,receipt=sha(f),
               balance_W=abs(r['conservation_error_W']),fixture=a['circuit']['fixture'])
    assert len(rows)==107
    report={}
    for mode in ('target','shielded'):
        chosen={k:r for k,r in rows.items()if r['mode']==mode}
        summary={}
        for x in (*NAMES,'C26','C29','C30'):
            k=max(chosen,key=lambda key:chosen[key]['peaks'][x])
            summary[x]=dict(case=k,peak_C=chosen[k]['peaks'][x])
        subset=[r for r in chosen.values()if r['mm']==.5 and r['state']=='nominal']
        assert len(subset)==24
        subset.sort(key=lambda r:r['peaks']['power'])
        assert len(set(r['tag'] for r in subset))==24
        report[mode]=dict(all_cases=len(chosen),maxima=summary,
            power_top=subset[-1]['tag'],power_top_C=subset[-1]['peaks']['power'],
            power_over_105=sum(r['peaks']['power']>105. for r in subset))
    return dict(boards=board,groups=report,cases=rows,max_balance_W=max(r['balance_W']for r in rows.values()))


def build(folder,check):
    data={key:extract(folder,key)for key in SETS}
    c=read(C26)
    assert c['case_limit_C']==100 and not c['release']and not c['hardware_verified']
    baseline=data['mated']['cases']
    for key,record in data.items():
        assert record['cases'].keys()==baseline.keys()
        for tag,v in record['cases'].items():
            assert baseline[tag]['fixture']==v['fixture']
        if key=='mated':continue
        earlier=c['highest_pad_by_layout'][key]
        f='case-'+earlier['case']+'.json'
        row=record['cases'][f]
        assert earlier['sha256']==row['receipt']
        assert earlier['C26_pad_peak_C']==row['peaks']['C26']
    info=dict(layouts=data,reader=sha(Path(__file__)),C26_screen=sha(C26),
              case_limit_C=c['case_limit_C'],hot_peak_V=c['hot_peak_V'],**HOLD)
    raw=json.dumps(info,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n'
    if not check:OUT.write_text(raw)
    assert OUT.read_text()==raw
    for name,t in data.items():
        for mode,r in t['groups'].items():
            print(name,mode,r['power_over_105'],r['power_top'],*[round(x['peak_C'],4)for x in r['maxima'].values()])


if __name__=='__main__':
    assert __debug__
    build(Path(sys.argv[1])/'board','--check'in sys.argv)
