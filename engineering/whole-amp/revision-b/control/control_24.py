"""Keep the 24 V control source separate. Reconcile six coil states and the isolated bias input."""
from pathlib import Path
from hashlib import sha256
import json
import math

R=Path(__file__).resolve().parents[1]
E=R/'evidence'
S=R.parent/'simulation'
A=R.parent/'aux-supply'/'results'
SOURCES=[S/(name+'.json') for name in ('control-supply-total','return-contact-drive',
              'primary-clamp-delay','screen-guard-drive','preamp-cut-driver','independent-bias-transfer',
              'control-supply-inrush')]+[A/'prebias-source-load.json',E/'guard-faults.json']


def close(a,b):
    assert math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10),(a,b)


def run():
    data={x.stem:json.loads(x.read_text()) for x in SOURCES}
    original=data['control-supply-total']
    driver=data['primary-clamp-delay']
    previous=data['prebias-source-load']
    bias=data['independent-bias-transfer']
    supply=data['guard-faults']
    assert bias['part']=='XP Power JCE0324D24' and bias['output_range_V']==[45.448,50.552]
    upper=bias['output_range_V'][1]
    assert previous['allocations_A']==dict(converter_input=.05,local_readout=.01,U7_return=.001)
    old=previous['allocations_A']['converter_input']
    ref,=[z for z in original['budgets'] if z['part']=='LRS-50-24' and z['thermal_fraction']==.5]
    assert ref['additional_fraction']==.8
    w=52.8*.5*.8
    a=2.2*.5*.8
    close(ref['budget_W'],w)
    close(ref['budget_A'],a)
    led=driver['led_assumed_A_each']
    high=driver['led_ceiling_A_each']
    close(led,.010)
    assert .017<high<.018
    dc=data['return-contact-drive']['dc']['additional_source_W']
    trip=data['screen-guard-drive']['maximum_feed_A']
    cut=data['preamp-cut-driver']['allocated_added_24V_A']
    close(trip+.00010,supply['load_A'])
    # The XP Power row lists no-load and full-load values at nominal input.
    # Bracket both by independent planning cases. Do not infer an inrush limit.
    examples=(('previous',old,led,trip),('previous current',old,high,supply['load_A']),
              ('nominal full load',.158,high,supply['load_A']),
              ('input allowance',.200,high,supply['load_A']),
              ('overload',.250,high,supply['load_A']))
    scenarios=[]
    assert len(original['rows'])==6
    for name,converter,opt,gate in examples:
        matrix=[]
        for source,prior in zip(original['rows'],previous['control_rows'],strict=True):
            u=source['rail_V']
            n=source['energized_contactors']
            assert (u,n)==(prior['rail_V'],prior['contactors'])
            close(source['audio_optical_W'],dc)
            close(source['coil_accessories_W'],u*n*led)
            close(source['preamp_guard_W'],u*cut)
            close(source['screen_guard_W'],u*trip)
            base=source['base_W']+dc+u*(n*led+cut+trip)
            close(source['total_W'],base)
            close(source['total_A'],base/u)
            demand=source['base_W']+dc+u*(n*opt+cut+gate)
            amps=demand/u+converter
            watts=demand+u*converter
            r=(w-demand)/u
            i=a-demand/u
            close(watts/u,amps)
            if name=='previous':
                close(prior['power_margin_W'],w-watts)
                close(prior['current_margin_A'],a-amps)
            matrix.append(dict(V=u,contactors=n,base_W=source['base_W'],optical_W=dc,
                     led_W=u*n*opt,guard_W=u*gate,preamp_W=u*cut,isolated_W=u*converter,
                     total_W=watts,total_A=amps,margin_W=w-watts,margin_A=a-amps,
                     maximum_converter_A=min(r,i),power_controls=r<=i,inside=w>=watts and a>=amps))
        assert len({(r['V'],r['contactors']) for r in matrix})==6
        scenarios.append(dict(name=name,input_A=converter,each_led_A=opt,screen_A=gate,states=matrix,
             margin_W=min(r['margin_W'] for r in matrix),margin_A=min(r['margin_A'] for r in matrix),
             maximum_converter_A=min(r['maximum_converter_A'] for r in matrix),within=sum(r['inside'] for r in matrix)))
    assert all(x['within']==6 for x in scenarios[:-1]) and scenarios[-1]['within']<6
    # The ideal ramp is an output-side check. No conversion-efficiency assumption is needed.
    series=6800*.99
    direct=upper/series
    rise=[]
    for us in (.5,10.):
        for ms in (20.,5.):
            capacitive=us*1e-6*upper/(ms*.001)
            rise.append(dict(across_both_uF=us,ramp_ms=ms,series_A=direct,capacitor_A=capacitive,
                peak_A=direct+capacitive,under_63mA_example=direct+capacitive<=.063,
                output_W=upper*(direct+capacitive)))
    assert [r['under_63mA_example'] for r in rise]==[True,True,True,False]
    check=data['control-supply-inrush']['comparison_at_220_setting']
    fuses=[r for r in check if r['rating_A'] in (3.15,4.)]
    assert len(fuses)==2 and fuses[0]['scaled_45A_shape']['remaining_A2s']<0<fuses[1]['scaled_45A_shape']['remaining_A2s']
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in [*SOURCES,Path(__file__)]}
    result=dict(hardware_verified=False,release=False,purchase=False,hashes=hashes,
            available_W=w,available_A=a,source=ref['part'],converter=bias['part'],
            scenarios=scenarios,ramp=rise,peak_output_limits_A=.063,fuse_comparison=fuses,
            note='24 V input allocation only. The 10 mA raw readout already supplies the restart monitors. The isolated converter runs between its outer terminals. No intentional U7 current flows through its floating midpoint. No timing, input-surge, reverse current or component approval.')
    (E/'control-24.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print([(r['name'],r['within'],r['margin_W'],r['margin_A'],r['maximum_converter_A']) for r in scenarios])
    print(rise)


if __name__=='__main__':run()
