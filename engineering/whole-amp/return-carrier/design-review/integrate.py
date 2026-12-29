"""Apply design changes in memory to the named K baseline. Export a pin schedule for T13."""
import csv, io, json, sys
from decimal import Decimal
from pathlib import Path
from pins import K, ROOT, digest
import guard
import verify
E=ROOT/'evidence'
RATING=ROOT.parent/'design-ratings/evidence'
def read(p):
    return json.loads(p.read_text())
def run():
    checked=verify.audit()
    assert checked==read(E/'checks.json')
    g=guard.run()
    assert g==read(E/'guard.json')
    led=read(RATING/'led.json')
    supply=read(RATING/'summary.json')
    send=read(ROOT.parent/'send-design/evidence/results.json')
    assert send['positions_per_pair']==48 and len(send['rows'])==24
    assert all(row['pass_tone_control'] for row in send['rows'])
    assert not send['automatic_play'] and len(send['early_release_speaker_V'])==6
    assert min(send['early_release_speaker_V'].values())>20
    assert len(led['single_opens'])==42
    # Bound the full guard load even when the clamp and the high driver overlap.
    add=(g['added_VP_uA']+g['added_V3_uA'])/1000+g['sink_mA']
    extra_loss=add/1000*100e-6/792e-6*1000
    opens=led['single_opens'].values()
    assert all(r['LED_min_mA']>=5 and r['left_mV']>extra_loss for r in opens)
    assert g['with_ramp_uA']<3000
    assert len(led['positions'])==44 and len(g['proposed_parts'])==13
    board=read(K/'evidence/identity.json')['components']
    order={}
    for ref,part in board.items():
        order[ref]={'origin':'K','mpn':part['fields'].get('Trial part',''),'code':part['fields'].get('China code',''),
                    'value':part['value'],'pins':part['pins']}
    for ref,part in led['positions'].items():
        order[ref]=dict(origin='LED',mpn=part['mpn'],code=part['code'],value=str(part['ohm'])+' ohm',
                        pins={'1':part['pad1'],'2':part['pad2']})
    for ref,part in g['proposed_parts'].items():
        assert ref not in order
        order[ref]=dict(origin='guard',mpn=part['part'],code=part['code'],value=part['value'],
                        pins={str(i):n for i,n in enumerate(part['pin_order'],1)})
    for ref in ('R9','R141'):
        order[ref]['origin']='guard'
        order[ref]['pins']['1']=g['replace_'+ref+'_1']
    # A value for sorting is not a tolerance guarantee.
    order['C9'].update(origin='fit example',mpn='0603CG8R0C500NT',code='',value='FIT Cg, 8 pF example')
    order['C6'].update(origin='fit example',value='FIT Cf, 18 pF example')
    assert len(board)==291 and len(order)==334
    nets={}
    for ref,row in order.items():
        for pin,net in row['pins'].items():
            if net:nets.setdefault(net,[]).append(ref+'.'+pin)
    assert not any(net.startswith('RL') and net.endswith('_1') for net in nets)
    for net,expected in {'SDCMD':'U26.10 R221.1','SAFE':'U29.1 R271.2 R273.1','FAULT_PULL':'R272.2 R9.1',
                          'CHECKED':'R273.2 R141.1','SENSE3':'U29.3 R227.2 R228.1','SD_LIM':'R221.2 R271.1'}.items():
        assert sorted(nets[net])==sorted(expected.split()),(net,nets[net])
    for n in range(1,6):assert len(nets['S'+str(n)])==2
    assert all(row['mpn'] for row in order.values() if row['origin']!='K')
    out=io.StringIO(newline='')
    w=csv.writer(out,lineterminator='\n')
    w.writerow(['reference','source','design_value','part_or_fit_example','China_reference','pin_assignment','approved_qty'])
    for ref,row in sorted(order.items()):
        w.writerow([ref,row['origin'],row['value'],row['mpn'],row['code'],
                   ' | '.join(k+'='+str(v) for k,v in row['pins'].items()),0])
    budget=supply['budget_mA']
    normal=led['J2_play_mA']+add
    v3short=led['J2_V3short_mA']+add
    fault=led['shorted_upper_J2_mA']+add
    assert normal<v3short<budget<fault
    # Source action is mandatory above the steady budget. No pass recorded for that fault.
    report=dict(guard_extra_mA=add,play_bound_mA=normal,V3short_sensitivity_mA=v3short,
          current_limit_mA=budget,source_fault_envelope_mA=fault,source_fault_pass=False,
          open_min_mV=led['one_limiter_min_mV']-extra_loss,base_positions=len(board),design_positions=len(order),
          priced_driver_only_CNY=str(sum(Decimal(s) for s in [supply['display_extension_CNY'],g['extra_display_CNY'],led['additional_CNY']])),
          largest_pedal_change_dB=max(r['max_change_dB'] for r in send['rows']),source_digest={},
          changes_in_native_files=False,hardware_verified=False,release=False)
    for p in (ROOT/'integrate.py',ROOT/'verify.py',ROOT/'path.svg',ROOT/'shutdown.svg',E/'guard.json',E/'checks.json',RATING/'led.json',RATING/'summary.json',ROOT.parent/'send-design/evidence/results.json'):
        report['source_digest'][str(p.relative_to(ROOT.parent))]=digest(p)
    return report,out.getvalue()

if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--save'],['--check'])
    doc,csv_out=run()
    for f,text in [('design.json',json.dumps(doc,indent=2)+'\n'),('driver.csv',csv_out)]:
        if sys.argv[1]=='--save':(E/f).write_text(text)
        else:assert text==(E/f).read_text()
    print({k:v for k,v in doc.items() if k!='source_digest'})
