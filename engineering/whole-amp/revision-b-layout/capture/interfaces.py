"""Convert each removable harness group to exactly one board component."""
from paths import R, W, read, CUSTOM

WIRE=read(R/'evidence/wire-map.json')
CONTACTS=WIRE['interfaces']
EXTRA={'main':["V1","V2","V3","V4","M-coil","M-grid","M-feed","M-in","M-ref","M-fb","RV1","RV2","RV3","RV4","RV5","RV6","RV7","RV8","RV9"],
       'power':["C-coil","C-rails","C-reset","P-bias","P-feed","P-raw","P-ct","P-heat","P-hv","P-preamp","P-screen"],'reverb':[]}
# Distinct reference ranges separate headers from legacy signal names.
START={'main':1001,'power':1101}
EXTERNAL={'main':{'R151','C151','J3','J4'},'power':{'R234'},'reverb':set()}
DIAGRAM={'main':set(),'power':{'JP020','JP021','JP022','JP023'},'reverb':set()}
DUMP='J1112'
MATE=read(W/'harness-integration/connector-contract.json')['candidate']
assert MATE['header']==WIRE['families']['MF4'][1]=='430450402'


def header(kind):
    if kind.startswith('G'):
        n=int(kind[1:])
        return f'Connector_Phoenix_GMSTB:PhoenixContact_GMSTBVA_2,5_{n}-G-7,62_1x{n:02d}_P7.62mm_Vertical'
    if kind.startswith('X'):
        n=int(kind[1:])
        return f'Connector_JST:JST_XH_B{n}B-XH-A_1x{n:02d}_P2.50mm_Vertical'
    if kind.startswith('PH'):
        n=int(kind[2:])
        return f'{CUSTOM}:PH{n}_ring'
    assert kind in ('MF4','HV2','VH2')
    return {'MF4':'Connector_Molex:'+MATE['footprint'],'HV2':CUSTOM+':PC16_1716846_trial',
            'VH2':'Connector_JST:JST_VH_B2P-VH-B_1x02_P3.96mm_Vertical'}[kind]


def connectors(board):
    result={}
    for i,key in enumerate(EXTRA[board]):
        c=CONTACTS[key]
        result['J'+str(START[board]+i)]=dict(key=key,type='G4' if key=='RV8' else c['type'],nets=c['contacts'],role=c['role'])
    if board=='power':
        # The chassis resistor is a load, never a direct link between these nets.
        result[DUMP]=dict(key='R234',type='VH2',nets=['U5_FILTERED_IN','DUMP_D'],
                          role='Chassis load, 2.7 ohms. Insulate the two leads.')
    return result


def parts(board):
    return {x['ref']:x for x in read(R/'evidence'/(board+'-packages.json'))['parts']}


def markers(board):
    return DIAGRAM[board] | {ref for ref,r in parts(board).items() if r['package']=='Renegade_Whole:WirePad_1.3mm'}


def ports(board):
    src=parts(board)
    grouped=connectors(board)
    removed=markers(board)
    consumed=set()
    for key,g in grouped.items():
        if key==DUMP:continue
        for p,n in zip(CONTACTS[g['key']]['labels'],g['nets']):
            if '.' not in p or p.split('.')[0] not in src:continue
            r,i=p.split('.')
            assert src[r]['pins'][i]==n and r in removed,(p,n)
            assert p not in consumed,p
            consumed.add(p)
    internal={'JM031.1','JM044.1'} if board=='main' else set()
    assert {r+'.'+k for r in removed for k in src[r]['pins']}==consumed | internal
    if internal:
        assert all(src[r.split('.')[0]]['pins']['1']=='CLEAN_OUT' for r in internal)
    for r,c in CONTACTS.items():
        if r in src:
            assert [src[r]['pins'][str(i+1)] or '-' for i in range(len(c['contacts']))]==c['contacts'],r
    return grouped
