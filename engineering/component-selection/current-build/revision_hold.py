"""Publish the frozen reconciled positions without releasing obsolete parts to the revised build."""
from pathlib import Path
import json
import re

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]/'whole-amp'/'revision-b'
CONTACT='../../whole-amp/revision-b/parts.html'


def rules():
    source=json.loads((BASE/'parts/positions.json').read_text())
    assert source['approved_quantity']==0 and not source['hardware_verified']
    index={}
    for row in source['decisions']:
        for ref in row['refs']:
            name=row['board']+' '+ref
            if name in index:raise ValueError(name)
            index[name]=row
    return index


def apply_review(rows):
    """Keep the board use column and prior supplier identities for comparison. Change order separately."""
    site=rules()
    edits=0
    seen=set()
    for row in rows:
        label=row.get('references','')
        stage=row['stage']
        if stage=='holds':
            q=site[label]
            seen.add(label)
            row.update(part=q['part'],url=CONTACT+'#open',
                notes=' '.join(s for s in (q['part'],q['ratings'],q['check']) if s))
        if stage in ('board','imports','harness'):
            prior=row['order']
            row['order']=0
            row['notes']=('Original fit and pack record only. Prior order column was '+str(prior)+
                          '. Hold assembly quantities. Review the revision B parts and harness. '+row.get('notes','')).strip()
            if 'R342' in label:
                row['item']='Retired K3 return. '+row['item']
            if 'R341' in label:
                row['item']='Remove R341 from this original group for revision B. '+row['item']
            if 'JR6' in label:
                row['notes']+=' Check each wire from the square +15 V pad. Ignore molded numbering.'
        if stage=='regulator sample' and label=='U7':
            # Keep the original sample identifiable. Exclude it from the active kit.
            assert site['PowerControl U7']['part']=='LM7915CT/NOPB'
            assert row['part']=='L7915CV'
            row.update(order=0,notes='Original ST sample only. Hold. Use TI LM7915CT/NOPB for the revision B review. Check the TI contacts, tab and input range.')
        if stage=='heater_divider':
            row['order']=0
            if row['part']=='MFR50SFTE52-100K':
                row.update(references='PowerControl R520 through R543',use=24,
                    notes='Hold until temperature and maximum voltage are verified. Count 24 once. Do not combine the old pack orders.')
            if row['part']=='MF0207FTE52-100R':
                row.update(references='External output heater midpoint only',use=8,
                    notes='Use four per arm at 6.3 V AC. Keep separate from R508 through R515. Verify the installed 98 to 102 ohm range.')
        if stage in ('board','imports'):
            for ref in ('R508','D205','C321','R31','C8'):
                if re.search(r'\b'+ref+r'\b',label):
                    row['notes']+=' '+site[('Main ' if ref in ('R31','C8') else 'PowerControl ')+ref]['check']
        if stage=='return_gain':
            row['order']=0
            row['notes']='Hold until the winding test and fit check. See the revised U901 return.'
            if label=='R909 fixed':
                g=site['Main R909']
                row.update(item='R909 fixed · '+g['ratings'],part=g['part'],supplier='DigiKey reference',
                        url='https://www.digikey.com/en/products/detail/yageo/RT0603BRD075K76L/1072598',
                        supplier_code='',alternate_url='')
                edits+=1
        if stage=='clean_tone_trial' or (stage=='tone_cap_samples' and 'C22' in str(row)):
            row.update(order=0,notes='Original comparison only. Leave out of the revision B selection.')
    assert edits==1 and len(seen)==30 and 'Main R909' in seen
    probe=site['PowerControl R508']
    assert probe['part']==site['PowerControl R509']['part']=='MFR50SFTE52-200R'
    rows.append(dict(stage='heater_divider',item='200 Ω, 0.5 W preamp midpoint · ±1%',part=probe['part'],
              supplier_code='C1373637',references='PowerControl R508 through R515',use=8,order=0,
              supplier='LCSC reference',url='https://www.lcsc.com/product-detail/C1373637.html',
              alternate_url='',notes='Use four per arm at 12.6 V DC. Check each installed resistor at 196 to 204 ohms. Confirm the supplier and delivered price.'))
    return rows
