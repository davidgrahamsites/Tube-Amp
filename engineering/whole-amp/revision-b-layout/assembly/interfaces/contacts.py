"""Trace every populated source pin through the T09 trial. No assignment of wire lengths."""
from allocation import compute,table,HEADERS,E,LOOM,Counter,json
from collections import defaultdict

def read(name):
    return json.loads((E/(name+'.json')).read_bytes())

def audits(rows):
    baseline=json.loads((LOOM/'branches.json').read_bytes())
    ports=baseline['slots']
    headers={a['header']+'.'+a['pin']:a for a in table(HEADERS)}
    assert ports.keys()==headers.keys()
    refs={r['original']:r for r in rows}
    actual=defaultdict(list)
    for name,link in baseline['links'].items():
        for side in link['sides']:
            for pin in side['pins']:
                actual[side['port']+'.'+str(pin)].append(name)
    kept={};report=[];existing=set();p1=set()
    for key,h in headers.items():
        ref=h['header'];existing.add(ref)
        if not ref.startswith('J101') or ref=='J1010':p1.add(ref)
        row=ports[key]
        assert h['net']==row['net'],(h,row)
        assert sorted(actual[key])==sorted(row['paths'])
        paths=[refs[t]for t in row['paths']]
        assert bool(paths)==(row['net']!='EMPTY')
        active=[v for v in paths if v['kind']in('harness','bond')]
        if active:
            assert len(active)==len(paths)==1
            kept.setdefault(ref,[]).append(int(h['pin']))
        report.append(dict(port=key,net=h['net'],mate=h['mate'],path=[v['path']for v in paths],group=[v['id']for v in paths],
                           far_end=h['far_end'],state='keep' if active else 'move' if paths else 'vacant'))
    assert len(existing)==57 and len(p1)==48
    assert {k:sorted(v)for k,v in kept.items()}==dict(J1006=[2,4],J1008=[1,2],J1009=[1],J1010=[1,2],J1104=[1],
        J1106=[5],J1107=[1],J1109=[1,2],J1112=[1,2],JC021=[1,2,3,4,5],JC022=[1,2],JM902=[1,2,3,4,5],JM907=[1,2],JR2=[1,2],JR3=[1,2])
    assert set(baseline['branches'])=={'J1101.1','J1102.1','J1102.2','J1102.3'}
    assert set(actual['J1102.1'])==set(actual['J1102.2'])=={'mrail','rrail','t05drv'}
    assert set(actual['J1102.3'])=={'mrail','rrail'} and set(actual['J1101.1'])=={'coil','rcoil'}
    controls=read('direct_identity')['control_map']
    lookup={(q['control'],q['terminal']):q for q in controls}
    assert len(lookup)==len(controls)==30
    assert {v['old']for v in controls if v['old']}=={r['port']for r in report if r['group']==['C01']}
    for v in controls:
        if v['old']:assert ports[v['old']]['net']==v['net']
    assert [lookup['RV7',str(i)]['net']for i in (1,2,3)]==['DR_BASS_BOTTOM','GND','GND']
    assert lookup['RV9','3']['net']=='PRES_TOP'
    reader=read('panel_board')['parts']['J902']
    for pin,net,*_ in reader['nets']:
        v=lookup['RV602',pin]
        assert net==v['net']and v['join']==['J902.'+pin]and v['old']is None
        report.append(dict(port='J902.'+pin,net=net,mate='PHR-3',path=['wetpot'],group=['H08'],far_end='Reader terminal pending',state='add'))
    assert [q['net']for q in report if q['state']=='add']==['CTRL_RETURN','PANEL_WIPER','VREF5']
    assert [ports['JR7.'+str(i)]['net']for i in (1,2,3)]==['VREF5','GND','WET_PWM']
    dock=[]
    for row in rows:
        if row['kind']!='dock':continue
        sides=baseline['links'][row['original']]['sides']
        if not all(v['pins']for v in sides):continue
        a,b=[[v['port']+'.'+str(m)for m in v['pins']]for v in sides]
        assert len(a)==len(b)==row['cores']
        for f,t in zip(a,b):
            assert ports[f]['net']==ports[t]['net'],(f,t)
            dock.append(dict(group=row['id'],path=row['path'],a=f,b=t,net=ports[f]['net']))
    assert len(dock)==17
    t05=read('native')['boards']['return']['parts']
    trial={'fxamp':['FX_LV_GAIN_OUT','GND'],'t05drv':['RAW','GND'],'t05low':['LO_P','LO_N'],
           't05enable':['E_SEND','E'],'t05play':['Pwire','P_SEND'],'t05match':['M_SEND','Mwire'],'t05series':['VP','R1_TOP']}
    ends=[]
    for i,(path,nets)in enumerate(trial.items(),1):
        key='J'+str(i)
        points={int(v['pin']):v['net'].split('/')[-1]for v in t05[key]['pads']}
        assert points==dict(enumerate(nets,1))and refs[path]['cores']==2
        assert any(v['port']=='T05.'+key for v in baseline['links'][path]['sides'])
        for pin,net in points.items():
            other={'fxamp':'JM906','t05drv':'J1102'}.get(path)
            destination=None
            if other:
                destination=other+'.'+str(pin)
                assert ports[destination]['net']==('+15V'if net=='RAW'else net)
            ends.append(dict(path=path,port='T05.'+key+'.'+str(pin),net=net,to=destination))
    p1.add('J902')
    mates={h['header']:h['mate']for h in headers.values()}
    mates['J902']='PHR-3'
    assert len(report)==185
    return dict(ports=report,shared=baseline['branches'],two_ends=dock,carrier=ends,
                retained=kept,mates=mates,stages=dict(original=sorted(existing),panel=sorted(p1),goal=sorted(set(kept)|{'J902'})),
                counts=dict(Counter(q['state']for q in report)))

if __name__=='__main__':
    print(audits(compute()[1])['counts'])
