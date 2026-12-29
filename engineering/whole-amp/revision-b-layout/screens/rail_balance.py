"""Keep OT source power, electrode power, feed heat and the external load on separate boundaries."""
from math import isclose, sqrt, tanh
from moments import deviation


def rail(nodes, key, legs, signed_mean):
    """Use archived moments only. Include a conservative covariance allowance."""
    source=nodes[key]
    rms,mean=source['rms'],source['mean']
    spread=sqrt(max(0.,rms**2-mean**2)+1e-13*rms**2)
    return dict(mean_V=mean,ripple_rms_allowance_V=spread,current_A=signed_mean,
                estimate_W=mean*signed_mean,missing_correlation_W=spread*sum(deviation(x,'A') for x in legs))


def supplies(c,nodes,regulated_current):
    """Trace two nested supply boundaries. Keep the raw screen node distinct from its regulator."""
    rect=nodes['cb506_rect']
    reservoir=rail(nodes,'b_main',[dict(mean_A=rect['mean'],rms_A=rect['rms'])],rect['mean'])
    charge=sum(c[k]['mean_A'] for k in ('Rstart','Rstage1','Rclose2'))
    assert abs(rect['mean']-charge)<1e-6
    raw=rail(nodes,'b_screen',[c['Rch']],c['Rch']['mean_A'])
    assert c['Rch']['nodes']==['b_main','choke'] and c['Rch']['value']=='75'
    outlets=('C26','Rcuton','Rbase_all','Remit_all','Ccutpar','Rmon_a_b_screen','Rmon_b_b_screen')
    assert {k for k,v in c.items() if 'b_screen' in v['nodes']}==set(outlets+('Dcutbody',))
    assert all(c[k]['nodes'][0]=='b_screen' for k in outlets)
    assert c['Dcutbody']['nodes']==['post_cut','b_screen']
    for k in ('Dcatch','Dspare'):
        assert c[k]['nodes']==['guard','b_main']
    source=raw['mean_V']
    drop=source-nodes['screen_limited']['mean']
    assert source>10 and drop>0
    # Both modeled guard loads coexist. Use the mean cutoff drop for the small nonlinear leakage.
    controls=(source-8)/76950+nodes['fallback_ma']['mean']/1000+drop/150000
    leakage=.0001*tanh(c['Rcuton']['mean_V']/.5)
    branches=sum(c[k]['mean_A'] for k in outlets+('Dcatch','Dspare'))-c['Dcutbody']['mean_A']
    error=raw['current_A']-regulated_current-branches-controls-leakage
    assert abs(error)<1e-6
    raw.update(regulator_current_A=regulated_current,control_estimate_A=controls,
               cutoff_dark_estimate_A=leakage,remaining_branches_A=branches,current_balance_A=error,
               regulator_check_error_W=drop*regulated_current-nodes['pass_heat']['mean'])
    reservoir.update(charge_balance_A=rect['mean']-charge,
                  choke_branch_estimate_W=reservoir['mean_V']*raw['current_A'],
                  choke_copper_W=c['Rch']['mean_W'])
    return dict(reservoir=reservoir,shared_screen_rail=raw)


def reduce(raw,window):
    c=raw['cards']
    nodes=raw['nodes']
    def amps(names):
        return sum(c[k]['mean_A'] for k in names)
    def heat(names):
        return sum(c[k]['mean_W'] for k in names)
    inflow=('Rstart','Rstage1','Rclose2','Dcatch','Dspare')
    outflow=('C29','C30','R501','Rch','RleakcanA','RleakcanB','Rmon_a_b_main','Rmon_b_b_main')
    for name in inflow:
        assert c[name]['nodes'][1]=='b_main'
    for name in outflow:
        assert c[name]['nodes'][0]=='b_main'
    assert {n for n,v in c.items() if 'b_main' in v['nodes']}==set(inflow+outflow)
    for name,left,right in [('CPR','pa_w','pb_w'),('RSLOW','tap_core','ot_4'),
            ('RSHIGH','sec_high','speaker'),('RLOAD','speaker','0'),('Rsnub','ot_4','snub'),
            ('Csnub','snub','0'),('R31','ot_4','nfb_node'),('Cfb','ot_4','nfb_node')]:
        assert c[name]['nodes']==[left,right]
    for name,ohm in [('RPA',90.52235),('RPB',90.52235),('RSLOW',.278055),
                     ('RSHIGH',.0420172),('Rsnub',4.7),('RLOAD',8.)]:
        assert float(c[name]['value'])==ohm
        assert isclose(c[name]['mean_W'],ohm*c[name]['rms_A']**2,abs_tol=1e-11)
    tubes=[window['V5'],window['V6']]
    # The winding drop resistors face out from the plates. CPR couples the two sides internally.
    primary=('RPA','RPB')
    ct=rail(nodes,'b_main',[c[k] for k in primary],-amps(primary))
    main_balance=amps(inflow)-amps(outflow)-ct['current_A']
    assert abs(main_balance)<1e-6,main_balance
    assert abs(ct['current_A']-sum(x['plate_mean_A'] for x in tubes))<1e-12
    plate=sum(x['plate_terminal_W'] for x in tubes)
    plate_k=sum(x['cathode_V']*x['plate_mean_A'] for x in tubes)
    k_span=sum((deviation(c['Clocal_'+key],'V')+deviation(c[shunt],'V'))*
               deviation(c['RP'+key],'A') for key,shunt in (('A','R110'),('B','R111')))
    winding=heat(('RPA','RPB','RSLOW','RSHIGH'))
    output=heat(('RLOAD',))
    assert abs(output-window['total_endpoint_W'])<1e-10
    # Use the tap voltage and feedback current RMS triangle bounds. Do not count all R31 heat
    # as drawn from the transformer since the far end also carries DC.
    feedback=(c['Rsnub']['rms_V']+c['Csnub']['rms_V'])*(c['R31']['rms_A']+c['Cfb']['rms_A'])
    stored=sum(c[k]['energy_drift_W'] for k in ('CPR','Csnub'))
    accounted=plate+plate_k+winding+output+c['Rsnub']['mean_W']+stored
    residue=ct['estimate_W']-accounted
    ct.update(current_balance_A=main_balance,plate_terminal_W=plate,
              plate_cathode_work_W=plate_k,cathode_correlation_W=k_span,
              winding_copper_W=winding,primary_W=heat(primary),secondary_W=heat(('RSLOW','RSHIGH')),
              damper_W=c['Rsnub']['mean_W'],damper_rms_A=c['Rsnub']['rms_A'],
              feedback_abs_bound_W=feedback,capacitor_drift_W=stored,remainder_W=residue,
              covered_by_missing_products=abs(residue)<=ct['missing_correlation_W']+k_span+feedback)

    feeds=('R41','R42')
    other=('Rdivider','Routcap','Rmon_a_screen_limited','Rmon_b_screen_limited')
    for k in feeds+other:
        assert c[k]['nodes'][0]=='screen_limited'
    assert {k for k,v in c.items() if 'screen_limited' in v['nodes']}==set(feeds+other)
    sf=rail(nodes,'screen_limited',[c[k] for k in feeds],amps(feeds))
    auxiliary=rail(nodes,'screen_limited',[c[k] for k in other],amps(other))
    screen=sum(x['screen_terminal_W'] for x in tubes)
    monitor=sum(x['monitor_removed_W'] for x in tubes)
    cathode_residual=sf['estimate_W']-screen-monitor-heat(feeds)
    assert abs(cathode_residual+heat(feeds)+sum(x['feed_proxy_W'] for x in tubes)-sf['estimate_W'])<1e-10
    # Independent product-of-means estimate and missing-correlation bound.
    k_reference=sum(x['cathode_V']*x['feed_mean_A'] for x in tubes)
    k_tol=sum(x['proxy_balance_bound_W'] for x in tubes)
    assert abs(cathode_residual-k_reference)<=k_tol+1e-9
    passed=nodes['pass_heat']['mean']
    sf.update(screen_terminal_W=screen,monitor_subtraction_W=monitor,screen_resistor_W=heat(feeds),
              feed_cathode_work_W=cathode_residual,cathode_reference_W=k_reference,
              product_tolerance_W=k_tol,screen_bound_W=sum(x['covariance_bound_W'] for x in tubes),
              control_and_reserve_W=auxiliary['estimate_W'],raw_rail_V=nodes['b_screen']['mean'],
              regulator_loss_W=passed,regulator_output_W=sf['estimate_W']+auxiliary['estimate_W'],
              regulator_input_W=sf['estimate_W']+auxiliary['estimate_W']+passed,
              regulator_correlation_W=sf['missing_correlation_W']+auxiliary['missing_correlation_W'])
    return dict(end_s=window['end_s'],plate_path=ct,screen_path=sf,
                supply=supplies(c,nodes,sf['current_A']+auxiliary['current_A']),
                load=dict(rms_A=c['RLOAD']['rms_A'],peak_A=c['RLOAD']['peak_A'],
                          rms_V=c['RLOAD']['rms_V'],fundamental_W=raw['fundamental_W'],
                          resistor_W=output,other_and_dc_W=output-raw['fundamental_W']))


def summary(budgets,profiles):
    """Keep the electrical maxima distinct. The associated time and case travel with each value."""
    rows=[(k,q) for k,v in budgets.items() for q in v]
    legs=[(k,x['end_s'],n,x[n]) for k,p in profiles.items() for x in p['windows'] for n in ('V5','V6')]
    result={}
    for field in ('counted_socket_and_electrodes_W','bypass_V','bypass_peak_A','release_W',
                  'cathode_V','plate_mean_A','plate_wire_W','plate_wire_rms_A','plate_wire_peak_A',
                  'shunt_rms_A','grid_return_W','grid_peak_A'):
        key,t,number,q=max((x for x in legs if x[3][field] is not None),key=lambda x:abs(x[3][field]))
        result[field]=dict(profile=key,end_s=t,side=number,value=q[field])
    for path,fields in dict(plate_path=('winding_copper_W','damper_W','primary_W','secondary_W'),
                            screen_path=('regulator_loss_W','regulator_input_W','screen_terminal_W'),
                            load=('resistor_W','rms_A','peak_A')).items():
        for field in fields:
            key,w=max(rows,key=lambda x:x[1][path][field])
            result[path+'.'+field]=dict(profile=key,end_s=w['end_s'],value=w[path][field])
    return dict(maxima=result,windows=len(rows),
             max_abs_main_current_error_A=max(abs(w['plate_path']['current_balance_A']) for k,w in rows),
             max_abs_screen_current_error_A=max(abs(w['supply']['shared_screen_rail']['current_balance_A']) for k,w in rows),
             energy_remainders_within_allowance=sum(w['plate_path']['covered_by_missing_products'] for k,w in rows))
