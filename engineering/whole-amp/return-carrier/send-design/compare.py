"""Compare bypass and unity-pedal routes using the fitted return and actual spring network."""
import json,sys
from source import HERE, AC, read, digest, receipts
sys.path.insert(0,str(AC.parent))
from circuit import k, net, np
from itertools import product

def db(ratio):
    return 20*np.log10(abs(ratio))

def study():
    proof=receipts()
    prior=read(AC/'center-ac.json')
    assert (prior['cf'],prior['cg'])==(1198.,744.)
    grid=k.GRID
    picks=np.searchsorted(grid,k.POINTS)
    s=2j*np.pi*grid
    # Nominal U900 voltage follower. Both channel outputs see identical dividers.
    shunt=1/(2/221000+1/(1180000+1/(s*100e-9)))
    divider=shunt/(9.9e6+shunt)*1180000/(1180000+1/(s*100e-9))
    send=1/(1+100.05*(1/10000+s*2e-9))
    def vector(x):
        return [float(v) for v in x[picks]]
    rows=[]
    for row in prior['rows']:
        d=k.variant(net(prior['p'],row['case'],row['stage'],row['trim_ohm'],744.),row['presence_ohm'],row['mode'])
        assert k.fingerprint(d)==row['deck']
        for card in ('Rpedal pedal tip 100','Clead tip 0 500p','Rpull tip 0 1meg','Rstop tip input6 1k',
                     'R601 IN_AC SEND_IN 1370000','R602 SEND_IN 0 100000.0','R612 FX_RETURN MIX_OUT 100000.0',
                     'Rtrimtop sendtop sendw 75000.0','Rtrimbottom sendw 0 25000.0','R605 driver drivecap 220'):
            assert card+'\n' in d,card
        w,_=k.sweep(d)
        # Derive Y from the reference tip, remove the 500 pF external cable, restore both normal contacts.
        y=(1/w['tip']-1)/100-s*500e-12
        normal=1/(1+100.10*y)
        pedal=send*w['tip']
        delta=db(pedal/normal)
        assert np.max(abs(delta))<.10
        j=w['fx_return']
        i=w['tank_A']
        assert np.max(abs(i))>0
        # The tank branch uses a measured 76 ohm winding. Check the current by the full passive loop.
        ztank=296+1/(s*2.2e-6)+s*.09472380238689147
        err=np.max(abs(i-w['driver']/ztank))
        assert err<1e-6,err
        anchor=.1/np.sqrt(2)
        assert abs(abs(j[picks[1]])*anchor-row['JR1_1k_Vrms'])<1e-8
        pack={key:row[key] for key in ('case','mode','presence_ohm','stage','deck')}
        rows.append(dict(**pack,delta_dB=vector(delta),max_change_dB=float(np.max(abs(delta))),
            jr1_normal_per_channel_V_V=vector(abs(j/w['tip']*normal*divider)),
            jr1_pedal_per_channel_V_V=vector(abs(j*send*divider)),
            dry_mix_Vrms=vector(abs(w['mix_out'])*anchor),
            jr1_Vrms=vector(abs(j)*anchor),spring_mArms=vector(abs(i)*anchor*1000),
            spring_max_mArms=float(np.max(abs(i))*anchor*1000),spring_peak_Hz=float(grid[np.argmax(abs(i))]),
            tank_loop_error_A_per_V=float(err),pass_tone_control=row['pass_band']))
    pairs=[]
    for case,stage,pres in product(k.ENDPOINTS,('fit','held'),k.PRESENCE):
        a,b=[q for q in rows if (q['case'],q['stage'],q['presence_ohm'])==(case,stage,pres)]
        assert {a['mode'],b['mode']}=={'active','muted'}
        pairs.append({key:float(max(abs(db(np.array(a[key])/b[key])))) for key in ('jr1_Vrms','dry_mix_Vrms','spring_mArms')})
    assert len(rows)==24 and all(r['pass_tone_control'] for r in rows)
    assert len(pairs)==12
    result=dict(**proof,ac_sha256=digest(AC/'center-ac.json'),grid_count=len(grid),spots=list(k.POINTS),
        divider_V_V=vector(abs(divider)),J3_per_U900_V_V=vector(abs(send)),rows=rows,
        spring_state_difference_dB={key:max(r[key] for r in pairs) for key in pairs[0]},
        hardware_verified=False,release=False)
    return result

def print_summary(d):
    rows=d['rows']
    print(d['positions_per_pair'],len(rows),d['spring_state_difference_dB'])
    for key in ('divider_V_V','J3_per_U900_V_V'):print(key,d[key])
    for key in ('jr1_normal_per_channel_V_V','jr1_pedal_per_channel_V_V','delta_dB','dry_mix_Vrms','jr1_Vrms','spring_mArms'):
        v=np.array([r[key] for r in rows])
        print(key,v.min(0),v.max(0))
    for key in ('spring_max_mArms','spring_peak_Hz','max_change_dB','tank_loop_error_A_per_V'):
        print(key,max(r[key] for r in rows))

if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--save'],['--check'])
    p=HERE/'evidence/results.json'
    data=study()
    print_summary(data)
    if '--save' in sys.argv:p.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    assert read(p)==data

