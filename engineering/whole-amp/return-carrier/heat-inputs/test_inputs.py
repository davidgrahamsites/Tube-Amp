"""Independent balance, state, branch and source regression tests for both input sets."""
import math
from collections import Counter
import basis
import calculate
import candidate
from support import close


def nodal(row,ac):
    """Direct 3-node calculation with J1 drive as the reference. Compare the reverse solution."""
    r3,r4,r5,r6,c1,cf,cg,rin,c10=row['fit']['corner']['after']
    s=2j*math.pi*row['request']['hz']
    p=1/(r3+1/(s*c1))
    h=1/r6+s*cf
    a=[[p+1/r4+1/r5,-1/r5,0,p*ac['J1_Vpk']],
       [-1/r5,1/r5+h,-h,0],[0,-1/r6,1/r6+s*cg,0]]
    for j in range(3):
        a[j]=[x/a[j][j]for x in a[j]]
        for i in range(3):
            if i!=j:a[i]=[x-y*a[i][j]for x,y in zip(a[i],a[j],strict=True)]
    d,u,o=[x[-1]for x in a]
    close(abs(o),ac['U1_Vpk'])
    for i,(dv,r)in enumerate([(p*(ac['J1_Vpk']-d)*r3,r3),(d,r4),(d-u,r5),(u-o,r6)],3):
        close(abs(dv)**2/(2*r),ac['support_W']['R'+str(i)])
    close(abs(o/(rin+1/(s*c10)))**2*rin*.5,ac['U2_signal_input_W'])


def check(case,expected):
    heat=case['support_W']
    assert set(heat)==expected and min(heat.values())>=0
    assert all(heat[x]==0 for x in calculate.DYNAMIC)
    assert all(heat[x]==0 for x in heat if x.startswith(('H','J','TP')))
    close(case['U2_control_input_W']+case['U2_signal_input_W'],case['U2_pin_W'])
    close(sum(heat.values()),case['support_total_W'])
    close(case['support_rail_A'],case['filter_A']+case['control_A']+2*case['bulk_A_each'])
    close(case['support_rail_A']*case['rail_V']+case['J1_import_W'],
          sum(heat.values())+case['external_contacts_W']+case['U2_pin_W'])
    close(case['rail_V']*(case['rail_V']+4)*.001,case['U2_idle_bundle_W'])
    assert 0<case['U2_idle_bundle_W']<case['U2_two_on_comparison_W']
    close(case['U2_AVCC_reserve_W'],.004*case['rail_V'])
    close(case['unmodeled_reserve_W'],.2 if case['stress'] else 0.)


def run():
    a=basis.read(calculate.DEST)
    b=basis.read(candidate.DEST)
    assert a==calculate.build()and b==candidate.build()
    d=basis.load()
    assert not any(t['hardware_verified']or t['release']for t in (a,b))
    assert Counter(x['Hz']for x in a['by_case'].values())=={20:18,1000:18,20000:18}
    native=set(d['pin'])
    assert len(native)==59 and len(native|{'R15','R16'})==61
    assert set(a['roles'])==native and len([k for k,v in a['roles'].items()if v=='allocate separately'])==5
    for t,expected in [(a,native),(b,native|{'R15','R16'})]:
        for group in [t['cases'],*t['rail_sensitivity'].values()]:
            assert group.keys()=={'idle','stress','signal'}
            for case in group.values():check(case,expected)
    for row in d['audio']['cases']:
        h=a['by_case'][row['case']]
        check(h,native)
        nodal(row,h)
        mod=candidate.board_trial(d,h)
        check(mod,native|{'R15','R16'})
        patch=b['overlay_15V']['signal']
        assert (h['support_W']|patch['replace_W'])==mod['support_W']
        for field,delta in [('support_rail_A','delta_rail_A'),('support_total_W','delta_support_W')]:
            close(h[field]+patch[delta],mod[field])
    idle=a['cases']['idle']
    close(idle['support_W']['U1'],15*2*.00056)
    close(idle['support_W']['R1'],7.5**2/22000)
    close(idle['support_W']['R2'],7.5**2/22000)
    close(idle['control_A'],15*(2/100000+1/133000))
    close(idle['U2_idle_bundle_W'],.285)
    close(idle['U2_two_on_comparison_W'],.4725)
    close(a['fault_low_control_only']['R_W']['R9'],.00225)
    for state,trial in a['controls_only'].items():
        p=trial['V']
        assert (p['SDZ']>=2 if 'J4_1'in state else p['SDZ']<=.8)
        assert (p['MUTE']<=.8 if 'J5_1'in state else p['MUTE']>=2)
        assert p['MODSEL']>=2
    ex=a['dynamic']['idle_example']
    close(ex['U2_W'],ex['residual_W']+ex['switch_pair_W'])
    close(ex['U2_W']+ex['cap_pair_W']+ex['choke_pair_W'],.285)
    assert min(ex.values())>0
    cc=a['dynamic']['cap_example']
    close(cc['W_each'][1]*1e3,d['caps']['stress']['by_audio_Hz']['20000']['combined_Arms']['heat_at_10_mohm_mW'])
    close(b['cases']['idle']['control_A'],15*(1/22000+1/100000+2/133000))
    close(b['cases']['idle']['support_W']['R13'],225/22000)
    close(b['cases']['idle']['support_W']['R16'],idle['support_W']['R12'])
    assert b['cases']['stress']['support_W']['R13']<15.75**2/(22000*.99)
    assert b['changed']['R15']['china_code']=='C2692823'
    limit=min(1e6*(.8/sh+(.8-v*j/(j+r))/(line+j*r/(j+r)))
              for v in (14.25,15.75)for j in (0.,33.)for r in (21780.,22220.)
              for line in (99000.,101000.)for sh in (42768.,43632.))
    close(limit,26.017536466856686)
    for t in b['rail_sensitivity'].values():
        st=t['stress']
        vc=st['control_V']['MUTE']
        close(st['rail_V']-st['J5_A']*33,
              (st['J5_A']+vc/(43200*.99))*22000*.99)
        close((st['J5_A']*33-vc)/(1e5*.99),vc/(43200*.99))
    print('PASS · 59 native / 61 trial · 54 fitted phasors and overlays · 18 case maps · 8 control states · idle balance')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run with checks enabled')
    run()
