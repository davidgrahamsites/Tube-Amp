"""Map all seven T05 wire pairs to their actual board holes in cabinet coordinates."""
import json,csv
from pathlib import Path
from sources import digest

WHOLE=Path(__file__).resolve().parents[4]
TRANS=WHOLE/'revision-b/sequence-protection/return-feed/evidence'
HDR=WHOLE/'return-carrier/design-review/evidence/driver.csv'
K=WHOLE/'return-carrier/revision-k/board/T05_Return.kicad_pcb'
KEYS=['fxamp','t05drv','t05low','t05enable','t05play','t05match','t05series']


def data(f):
    return json.loads(f.read_bytes())


def tails(plan,table,branches):
    board=plan['boards']['T05']
    assert board['origin']==[248.,127.6,287.]
    assert board['axes']==[[-1,0,0],[0,0,1],[0,1,0]]
    native=data(TRANS/'footprints.json')
    assert digest(K)==native['board_sha256']==board['board_hash']
    with HDR.open(encoding='utf-8-sig') as f:
        reference={row['reference']:row['pin_assignment']for row in csv.DictReader(f)}
    links={r['key']:r for r in table}
    by_key={}
    for i,name in enumerate(KEYS,1):
        port='J'+str(i)
        pins=native['parts'][port]['pads']
        assert set(pins)=={'1','2'}
        values=dict(item.split('=') for item in reference[port].split(' | '))
        route=links[name]
        end=int(name=='fxamp')
        side=route['sides'][end]
        assert route['leads']==2 and side['host']=='T05' and side['port']=='T05.'+port
        assert side['axis']==1 and side['side']==1
        area=board['ports'][port]
        pair=[]
        for j in ('1','2'):
            pad=pins[j]
            net=pad['net'].split('/')[-1]
            assert net==values[j]
            x,y=pad['center_mm']
            pos=[round(338.-x,5),127.6,round(y+222.,5)]
            assert all(area[a]<=pos[a]<=area[a+3] for a in range(3))
            assert pad['drill_mm']==(1.15 if i in (2,3)else .85)
            peer=None
            if i<=2:
                target=('JM906' if i==1 else 'J1102')
                s=route['sides'][1-end]
                assert s['port']==target and s['pins']==[1,2]
                key=target+'.'+j
                other=branches['slots'][key]
                assert other['net']==('+15V' if net=='RAW' else net) and name in other['paths']
                peer=key
            pair.append(dict(pad=port+'.'+j,net=net,peer=peer,xyz=pos,drill=pad['drill_mm']))
        by_key[name]=dict(contacts=pair,reverse=end,port=port)
    assert by_key['t05play']['contacts'][0]['net']=='Pwire'
    assert by_key['t05series']['contacts'][0]['net']=='VP'
    assert all(by_key[k]['contacts'][0]['xyz'][0]<by_key[k]['contacts'][1]['xyz'][0] for k in ('t05play','t05series'))
    return by_key
