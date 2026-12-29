"""Check the published order columns against the frozen count and revision B changes."""
from pathlib import Path
from collections import Counter
import json
import csv
from inventory import digest,M,R,OUT,inventory


def check():
    sites=inventory()
    with (M/'buy-list.csv').open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.DictReader(f))
    review={'board','imports','harness','return_gain','clean_tone_trial','holds','do_not_fit','heater_divider'}
    omit=[row for row in rows if row['stage'] in review]
    assert all(r['order']=='0' for r in omit)
    held={r['references']:r for r in rows if r['stage']=='holds'}
    assert len(held)==30
    assert held['PowerControl U7']['part']=='LM7915CT/NOPB'
    prior,=[r for r in rows if r['stage']=='regulator sample' and r['references']=='U7']
    assert prior['part']=='L7915CV' and prior['order']=='0'
    loads=[r for r in rows if r['stage']=='speaker_load']
    assert len(loads)==2 and all(r['order']=='0' for r in loads)
    for v in sites:
        if v['old_state']=='holds':
            h=held[v['board']+' '+v['ref']]
            assert h['part']==v['trial'] and v['check'] in h['notes']
    groups={r['part']:int(r['use']) for r in rows if r['stage']=='heater_divider'}
    assert {k:v for k,v in groups.items() if v}=={'MFR50SFTE52-100K':24,'MFR50SFTE52-200R':8,'MF0207FTE52-100R':8}
    by_site={(v['board'],v['ref']):v for v in sites}
    for board,key in [('PowerControl','power'),('Main','main'),('Reverb','reverb')]:
        p={v['ref']:v for v in json.loads((OUT/(key+'-packages.json')).read_text())['parts']}
        for (b,ref),v in by_site.items():
            if board!=b:continue
            if v['decision']=='leave empty':
                assert ref not in p or not p[ref]['mpn'],ref
            if v['trial']:
                assert ref in p,(b,ref)
                if p[ref]['mpn']:assert v['trial']==p[ref]['mpn'],(b,ref)
        if key=='power':
            assert all(p[f'R{i}']['mpn']=='MFR50SFTE52-200R' for i in range(508,516))
            assert all(p[f'R{i}']['mpn']=='MFR50SFTE52-100K' for i in range(520,544))
    gain,=[r for r in rows if r['references']=='R909 fixed']
    assert gain['part']=='RT0603BRD075K76L' and gain['supplier_code']==''
    assert not any(x['part']=='PTFR0805B4K99P9' and x['stage']=='return_gain' for x in rows)
    assert not any('C22' in r['references'] and r['stage']=='tone_cap_samples' and r['order']!='0' for r in rows)
    assert sum(int(r['use']) for r in rows if r['stage'] in ('board','imports'))==202
    pages=['current-buy-list.html','current-parts.html','power-selection-review.html','retail-packs.html']
    for name in pages:
        text=(M/name).read_text()
        assert 'mainland-one-amp.csv' not in text and 'revision-b/' in text,name
        assert 'Align cavity 1 with square' not in text
    shopping=(M/'current-buy-list.html').read_text()
    assert '26 W total' in shopping and '53.66 W' in shopping
    assert 'LM7915CT/NOPB' in shopping and 'C2865072' in shopping
    assert 'RT0603BRD075K76L' in shopping and 'PTFR0805B4K99P9' not in shopping
    assert 'Do not rely on molded cavity numbers' in shopping and '2.091 kΩ' in shopping
    result=dict(heater_groups=groups,hardware_verified=False,board_purchase_approved=False,
       limits='The original register still lists parts. Earlier supplier imports contain reference use quantities. Do not submit them. The loose winding fixture is separate.',
       zero_order=dict(Counter(row['stage'] for row in omit)),R909=gain['part'],
       checked={name:digest(M/name) for name in pages+['buy-list.csv','revision_hold.py','current-buy-list.template']})
    print(result['zero_order'])
    (OUT/'purchase-check.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':check()
