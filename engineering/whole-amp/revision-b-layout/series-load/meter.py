"""Join both low-line supply tests. Apply the local rail equations once and export the eleven meter choices."""
import local_rails as local
from local_rails import *
AUDIO=L/'audio-feed/evidence'
FAULT=E/'fault-input.json'
FILE=E/'controls.json'
JS=E/'controls.js'


def sweep(folder):
    supply=Supply(folder/'board')
    paths=read(PATHS)
    modes=probes()
    assert modes==(.01,.05)
    with np.load(RAW,allow_pickle=False)as t:foil=t['enable'][:,4:]
    rails={name:x['results']['reduced']['mohm']/1000 for name,x in paths['series'].items()}
    before=rails['+15V']
    wider=read(AUDIO/'paths.json')
    assert wider['prior']==paths['boards']['direct'] and wider['changed']==['+15V']
    after=wider['foil']['+15V']['mohm']/1000
    assert abs(read(AUDIO/'rail-pilot.json')['summary']['revised_mohm']*.001-after)<1.e-11
    target=paths['limits']['+15V']['target_mV']
    assert target==50
    raw=[]
    for f in (CASES,FAULT):
        q=read(f)
        assert all(q['inputs'][k]==v for k,v in supply.inputs.items())
        raw+=q['cases']
    old={q['extra_mA']:q for q in read(OUTPUT)['rows']}
    revised={q['increment_mA']:q for q in read(AUDIO/'rail-pilot.json')['rows']}
    table=[]
    for case in sorted(raw,key=lambda z:z['increment_mA']):
        i=case['index']
        assert i==61 and case['line_V']==198
        ma=case['increment_mA']
        limit=case['valid_input']
        line=case['positive_V'][0]
        assert (line>=16)==limit
        first=calculate(case,supply.currents['rows'][i],paths,foil,rails,modes)
        second=calculate(case,supply.currents['rows'][i],paths,foil,{**rails,'+15V':after},modes)
        assert first['raw']==second['raw'] and first['audio']['-15V']==second['audio']['-15V']
        a,b=(x['audio']['+15V'] for x in (first,second))
        if ma in old:
            assert check.diff(first,old[ma])<1.e-10
            for m in ('normal','joint'):
                assert abs(b[m]['drop_V']-revised[ma][m]['after_V'])<1.e-10
        assert first['digest']==second['digest']==case['digest']
        assert a['current_A']==b['current_A']
        out=dict(ma=ma,ip=a['current_A'],im=first['audio']['-15V']['current_A'],raw=line,usable=limit,
                  old_U4_V=case['old_feed']['U4_V'],U4_V=case['U4_V'],U6_V=first['raw']['trace_only_V'],
                  key=case['digest'],original=a,wider=b)
        table.append(out)
    assert len({x['ma']for x in table})==len({x['key']for x in table})==11
    assert [x['ma']for x in table if not x['usable']]==[41,47,48,51,59]
    assert [x['ma']for x in table if x['usable']and x['original']['joint']['margin_V']<0]==[36,37,38,39,40]
    assert all(x['wider']['joint']['margin_V']>0 for x in table if x['usable'])
    files=[CASES,FAULT,PATHS,RAW,OUTPUT,AUDIO/'paths.json',AUDIO/'rail-pilot.json',Path(local.__file__),Path(__file__)]
    return dict(rows=table,limit=target,routes=dict(original=before*1000,wider=after*1000),
        **HOLD,inputs={str(f.relative_to(L)):sha(f)for f in files})


def main(root,verify):
    result=sweep(root)
    data=json.dumps(result,sort_keys=True,allow_nan=False,separators=(',',':'))
    for file,txt in [(FILE,data+'\n'),(JS,'window.RENEGADE_FEED='+data+';\n')]:
        if not verify:file.write_text(txt)
        assert file.read_text()==txt
    print('meter.py',[(k['ma'],round(k['raw'],6),round(k['wider']['joint']['drop_V']*1000,4))for k in result['rows']])


if __name__=='__main__':
    assert __debug__
    main(Path(sys.argv[1]),'--check'in sys.argv)
