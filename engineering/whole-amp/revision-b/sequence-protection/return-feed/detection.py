"""Compare an optical-branch shunt with the signed T05-K current envelope."""

SHUNT=4.70
LIMIT=1740.
NEW_LOAD=.550    # mA from the source. Include the new divider and switch.
BIAS=.010        # mA per sense input. Retain this bound as a hot test condition.


def network(state):
    old=state['base']
    led=state['led']
    bank=dict(state['bank'],R258=22000)
    out=dict(state['out'])
    low,high=led['healthy']['Vmin'],led['healthy']['Vmax']
    def req(no):
        ro=1/sum(1/r for k,r in out.items()if k!=no)
        rl=1/sum(1/r for k,r in bank.items()if k!=no)
        # Both detector inputs can draw bias. Keep the older 70 uA allowance.
        il=1000*(9.8e-6+low/(1.02*ro)-70e-6-1.5/99000)-2*BIAS
        im=1000*(10.2e-6+high/(.98*ro))
        resistance=rl+SHUNT
        # Give no benefit for sense current in the voltage-drop check.
        need=8+high+(11+1.01*resistance)*im/1000
        earlier=led['healthy'] if no=='none' else led['single_opens'][no]
        have=earlier['VP_100us_V']-old['guard_extra_mA']*.1/792
        return dict(open=no,LED_min_mA=il,maximum_mA=im,series_ohm=resistance,
                    hold_mV=(have-need)*1000,VP_need_V=need,VP_available_V=have)
    cases=[req(key) for key in ['none',*sorted(out),*sorted(bank)]]
    assert len(cases)==43 and min(row['LED_min_mA'] for row in cases)>=5.
    assert min(row['hold_mV'] for row in cases)>40.
    return cases


def thresholds(fast=False):
    # Use TI section 7.3.7 for the fast setting. Hold 1 mV for overdrive.
    naf=.500 if fast else 0.
    errors=dict(offset=.650 if fast else .500,drift=.050,common=.120,rail=.027,layout=.100)
    v=sum(errors.values())
    low=LIMIT*.997*.01985-v-naf
    high=LIMIT*1.003*.02015+v-naf
    return dict(setting_us=10 if fast else 50,naf_mV=naf,error_mV=errors,low_mV=low,high_mV=high,
      earliest_mA=low/(SHUNT*1.01)-BIAS,latest_mA=high/(SHUNT*.99)+BIAS,
      overdrive_mA=(high+1)/(SHUNT*.99)+2*BIAS)


def evaluate(state,fast=False):
    b=state['base']
    rows=network(state)
    sense=thresholds(fast)
    top=rows[0]['maximum_mA']
    other=b['play_bound_mA']-top
    charge=b['current_limit_mA']
    peak=15750/(rows[0]['series_ohm']*.99)+2*BIAS
    assert 0<top<sense['earliest_mA']<sense['latest_mA']<sense['overdrive_mA']<peak<30.
    # One fault at a time. V3 short keeps U10 intact.
    envelope=dict(play=b['play_bound_mA']+NEW_LOAD,V3_short=b['V3short_sensitivity_mA']+NEW_LOAD,
       untripped=other+sense['overdrive_mA']+NEW_LOAD,
       while_tripping=other+peak+NEW_LOAD+.200,after_block=other+NEW_LOAD+.200)
    allowance=charge-max(v for k,v in envelope.items() if k!='while_tripping')
    assert allowance>0 and envelope['while_tripping']>charge
    return dict(opens=rows,threshold=sense,steady_limit_mA=charge,other_mA=other,
      prior_fail_mA=b['source_fault_envelope_mA'],guard_ceiling_mA=NEW_LOAD,
      branch_max_mA=peak,bounds_mA=envelope,minimum_spare_mA=allowance,
      hottest_shunt_mW=peak**2*SHUNT*1.01/1000,
      open_current_margin_uA=1000*(min(v['LED_min_mA']for v in rows)-5),
      worst_hold_mV=min(v['hold_mV']for v in rows),thermal_verified=False)
