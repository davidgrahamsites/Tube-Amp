"""Apply the optional control change only to a separate heat allocation."""
from pathlib import Path
import json
from math import fsum
import basis
import calculate
import support as s

DEST=calculate.DEST.with_name('candidate_controls.json')
MATCH={'R13':'R1','R15':'R3','R16':'R12'}
WIRES={'R13':['BENCH_15V','MUTE_CMD'],'R15':['MUTE','GND'],'R16':['MODE_BD','GND']}


OFFERS=[basis.B/'return-duration/resistors.json',basis.B/'bridge-support/offers.json']


def purchase_trials(d):
    available={row['product']['productCode']:row for source in OFFERS for row in basis.read(source)['offers']}
    parts={}
    for k,orig in MATCH.items():
        code='C2692823' if k=='R15' else d['pin'][orig]['fields']['China code']
        entry=available[code]
        item=entry['product']
        assert item['productModel']==('PTFR0603B43K2N9' if k=='R15' else d['pin'][orig]['fields']['Trial part'])
        assert item['encapsulationModel']=='0603' and entry['url'].startswith('https://item.szlcsc.com/')
        parts[k]=dict(same_value_as=orig,pins=WIRES[k],ohm=d['ohm'][orig],part=item['productModel'],
                      china_code=code,china_offer=entry['url'],order=False)
    return parts


def board_trial(d,base):
    """Both contacts closed. Keep the native SDZ leg and drive conditions."""
    v,high=base['rail_V'],base['stress']
    factor=.99 if high else 1.
    a=d['control']['control']['assumptions']
    sink=a['high_sink_uA']*1e-6 if high else 0.
    contact=a['contact_ohm'][int(high)]
    r8,r13,r14,r15,r16=[d['ohm'][MATCH.get(k,k)]*factor for k in ['R8','R13','R14','R15','R16']]
    mode=(v-r8*sink)*r16/(r8+r16)
    i8=(v-mode)/r8
    s.close(i8,mode/r16+sink)
    # MUTE is low. Unknown low input bias is set to zero here.
    cmd=v*contact/(r13+contact+r13*contact/(r14+r15))
    i13=(v-cmd)/r13
    i14=cmd/(r14+r15)
    j5=i13-i14
    mute=i14*r15
    s.close(j5*contact,cmd)
    heat=base['support_W'].copy()
    heat.update(R8=i8*i8*r8,R13=i13*i13*r13,R14=i14*i14*r14,R15=i14*i14*r15,R16=mode**2/r16)
    pins=dict(SDZ=base['control_V']['SDZ'],MUTE=mute,MODSEL=mode)
    ctrl=i8+i13+base['J4_A']
    pin=(mode+pins['SDZ'])*sink
    outer=(base['J4_A']**2+j5**2)*contact
    s.close(ctrl*v,fsum(heat['R'+str(i)]for i in range(7,17))+pin+outer)
    rail=base['support_rail_A']+ctrl-base['control_A']
    p2=base['U2_signal_input_W']+pin
    total=fsum(heat.values())
    s.close(rail*v+base['J1_import_W'],total+p2+outer)
    return dict(base,support_W=heat,support_total_W=total,control_A=ctrl,control_V=pins,J5_A=j5,
        support_rail_A=rail,U2_control_input_W=pin,U2_pin_W=p2,external_contacts_W=outer,
        delta_rail_A=ctrl-base['control_A'],delta_support_W=total-base['support_total_W'])


def build():
    baseline=basis.read(calculate.DEST)
    assert baseline==calculate.build()
    d=basis.load()
    parts=purchase_trials(d)
    assert [a['ohm']for a in parts.values()]==[22000,43200,33000] and d['ohm']['R14']==100000
    def patch(cases):return {k:board_trial(d,base)for k,base in cases.items()}
    cases=patch(baseline['cases'])
    overlays={}
    for k in ('signal','stress'):
        q=cases[k]
        overlays[k]={key:q[key]for key in ['control_A','control_V','J5_A','U2_control_input_W',
            'external_contacts_W','delta_rail_A','delta_support_W']}
        overlays[k]['replace_W']={r:q['support_W'][r]for r in ['R8','R13','R14','R15','R16']}
    return dict(schema='T05-A.candidate-controls.v1',hardware_verified=False,release=False,
        status='Optional 61-reference heat trial only. Native T05-A uses the original 59 references.',
        source_sha256_relative_to_whole_amp=basis.fingerprints([calculate.DEST,Path(__file__).resolve(),*OFFERS]),
        changed=parts,cases=cases,rail_sensitivity={v:patch(t)for v,t in baseline['rail_sensitivity'].items()},
        overlay_15V=overlays,
        instructions=['Use a complete case in place of the native case. Do not add two maps.',
        'For any fitted nominal 15 V row, replace the five resistor watts from overlay_15V.signal.',
        'Add delta_rail_A and delta_support_W to native support_rail_A and support_total_W.',
        'Replace control fields, J5_A and external_contacts_W. Rebuild U2_pin_W from U2_signal_input_W plus the new U2_control_input_W.',
        'Both contacts closed. Ideal low MUTE pin. No credit for power loss, startup or unknown low bias.'])


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run with checks enabled')
    data=build()
    temp=DEST.with_suffix('.tmp')
    temp.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    assert basis.read(temp)==data
    temp.replace(DEST)
    print(DEST)
    for k,v in data['cases'].items():print(k,v['control_A'],v['support_total_W'],v['control_V'])
