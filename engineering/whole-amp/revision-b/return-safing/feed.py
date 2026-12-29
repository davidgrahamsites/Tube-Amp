"""Reconcile the carrier feed with existing U6 allocations. No thermal or supply solve."""
from csv import DictWriter
from io import StringIO
from math import isclose
from records import D,W,E,read
from logic import TRIAL
from logic_power import replace

U=D.parent/'evidence'
B=W/'revision-b-layout/evidence'
RAILS=(14.5,15.,15.4)
DROPS=(0.,.9)
TAPS=('idle','expansion_stress')


def inputs():
    source=read(U/'bridge-budget.json')
    mode=read(W/'simulation/return-mode-current.json')
    pulses=read(U/'carrier-load.json')
    alloc=source['available_A']
    assert abs(alloc-.059600421156996736)<1e-12 and alloc==pulses['available_A']
    for r in pulses['scenarios']:
        assert abs(bd(mode,r['rail_V'],r['right_enabled'])-r['pvcc_A'])<1e-12
    return mode,alloc


def bd(mode,v,on):
    rows=mode['tables']['BD']['published_by_V']
    side='right_on_mA' if on else 'right_off_mA'
    assert 12<=v<=18
    return .001*(rows['12'][side]+(v-12)*(rows['18'][side]-rows['12'][side])/6)


def terms(x,mode):
    old=replace(x,0.)
    u1=old['U1_removed_mA']*.001
    logic=old['controls_removed_mA']*.001
    r1=x['transfer']['divider_A']
    avcc=x['added_AVCC_W']/15
    bulk=(x['parts_W']['C21']+x['parts_W']['C24'])/15
    assert abs(avcc-(.004 if x['stress'] else 0.))<1e-10
    assert abs(bulk-(.0001 if x['stress'] else 0.))<1e-10
    rest=x['active_15V_A']-logic-u1-r1-avcc-bulk-bd(mode,15.,False)
    # Preserve the entire net remainder, including recorded extra losses and distribution copper.
    return dict(u1_15_A=u1,logic_15_A=logic,divider_15_A=r1,analog_A=avcc,bulk_A=bulk,
         field_W=15*rest,unmodeled_W_inside=x['additional_unknown_W'],legacy_RAW_screen_mA=old['RAW_mA'])


def controlled(v,values=TRIAL):
    a,h,p,b,z,leak=values
    return v*(1/a+1/h+2/b+1/1e5)/.99+3*leak


def stress(data,mode,j2,d1,on,controls=TRIAL,led=None,va=.005):
    # J2 is after the positive lead drop. D1 drop includes any further VP path loss in this sensitivity.
    v=j2-d1
    # The old divider included leakage. Scale its resistive component and retain all existing leakage.
    # Use the archived maximum at low VP instead of claiming the decline in divider load.
    divider=data['divider_15_A']*max(1.,v/15)
    led=2*j2/(4*494.01) if led is None else led
    components=dict(bridge_A=bd(mode,v,on),field_A=data['field_W']/v,
         control_A=controlled(v,controls),VP_sense_A=v/(343000*.99),PARK_A=v/(86400*.99),
         divider_A=divider,analog_A=data['analog_A'],bulk_A=data['bulk_A'])
    vp=sum(components.values())
    return dict(**components,VP_A=vp,VP_V=v,VA_A=va,LED_A=led,RAW_A=vp+va+led)


def label(v,d,on):
    return 'J2_%d_drop_%d_%s_mA'%(round(v*10),round(d*10),'on' if on else 'off')


def rows():
    mode,base=inputs()
    archive=read(E/'board-loads.json')['results']
    assert len(archive)==576
    output=[]
    for name,x in archive.items():
        a=terms(x,mode)
        old=a.pop('legacy_RAW_screen_mA')+1000*controlled(15.75)
        row=dict(key=name,code=x['code'],f_kHz=x['frequency_khz'],foil=x['foil'],feed=x['feed'],
             old_controls=x['controls'],stress=int(x['stress']),old_board_A=x['active_15V_A'],
             **a,previous_RAW_screen_mA=old)
        for v in RAILS:
            for d in DROPS:
                for on in (False,True):
                    point=stress(a,mode,v,d,on)
                    row[label(v,d,on)]=point['RAW_A']*1000
        output.append(row)
    return output


def csv_body(output):
    stream=StringIO()
    writer=DictWriter(stream,fieldnames=output[0].keys(),lineterminator='\n')
    writer.writeheader()
    writer.writerows(output)
    return stream.getvalue()


def compare(output):
    mode,base=inputs()
    cases=[]
    for v in RAILS:
        for d in DROPS:
            for on in (False,True):
                key=label(v,d,on)
                peak=max(output,key=lambda r:r[key])
                hi=peak[key]
                loads=stress(peak,mode,v,d,on)
                steps={str(k):sum(r[key]>1000*base+k for r in output)for k in (0,30,35,40)}
                cases.append(dict(J2_V=v,drop_V=d,right_on=on,peak=peak['key'],max_mA=hi,
                    min_mA=min(r[key]for r in output),add_U6_mA=hi-1000*base,counts_above=steps,parts=loads))
    return cases


def u6(cases):
    # Retain the input voltage of each existing rectifier run. No feedback or temperature extrapolation.
    original=read(U/'aux-currents.json')
    limits=read(U/'aux-limits.json')
    assert len(original['rows'])==len(limits['rows'])==464
    base=inputs()[1]
    checks=[]
    for record,step in ((limits,0),(read(B/'carrier-full.json'),30),(read(B/'carrier-35.json'),35)):
        stats=[]
        for item in record['rows']:
            x=original['rows'][item['index']]
            assert item['mode']==x['mode'] and item['line_V']==limits['rows'][item['index']]['line_V']
            assert x['extra_U6_A']==base
            i=x['out_A']['U6']+.001*step
            if step:
                assert item['increment_mA']==step and abs(item['U6_out_A']-i)<1e-10
            v=item['upper_V']['U6']
            power=i*(v-14.5)+v*x['ground_A']['U6']
            assert abs(item['peak_W']['U6']-power)<1e-8
            stats.append((x,v,power))
        for case in cases:
            d=case['add_U6_mA']*.001
            result=[]
            for x,v,power in stats:
                target=x['out_A']['U6']+d
                input_A=target+x['ground_A']['U6']
                increment=(d-step*.001)*(v-14.5)
                result.append(dict(index=x['index'],mode=x['mode'],out_A=target,input_A=input_A,
                    IP_A=x['raw_A']['IP']+d,IN_A=x['raw_A']['IN'],prior_W=power,
                    added_vs_step_W=increment,added_vs_0_W=d*(v-14.5),held_upper_V=v,
                    peak_W=power+increment,if_matched_output_W=input_A*v-case['J2_V']*target))
            def peak(field,category=None):
                return max((r for r in result if category is None or r['mode']==category),key=lambda r:r[field])
            checks.append(dict(reference_mA=step,J2_V=case['J2_V'],drop_V=case['drop_V'],
                right_on=case['right_on'],add_U6_mA=case['add_U6_mA'],count=len(result),
                highest_loss=peak('peak_W'),highest_added=peak('added_vs_step_W'),
                expansion_added=peak('added_vs_step_W','expansion_stress'),highest_input=peak('IP_A')))
    return checks
