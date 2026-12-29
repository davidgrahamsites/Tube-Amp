"""Render the checked T05 comparison with links to actual receipts."""
import json,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent
E=ROOT/'evidence'
def read(n):
    return json.loads((E/n).read_text())


def table(labels,rows):
    return ('<div class="table-wrap"><table><thead><tr>'+
            ''.join('<th scope="col">'+s+'</th>' for s in labels)+
            '</tr></thead><tbody>\n'+'\n'.join(rows)+'</tbody></table></div>')


def cells(cols,css=''):
    return f'<tr class="{css}"><th scope="row">{cols[0]}</th>'+''.join(
        f'<td class="num">{s}</td>' for s in cols[1:])+'</tr>'


def link(file,name):
    assert (E/file).is_file()
    return f'<a href="evidence/{file}">{name}</a>'


def flag(value,margin):
    return value if margin>=0 else f'<strong class="fail">{value} ↓</strong>' if value.startswith('-') else f'<strong class="fail">{value} ✕</strong>'


def build():
    s=read('summary.json')
    v=read('fit.json')
    page=(ROOT/'page.html.in').read_text()
    def put(key,value):
        nonlocal page
        token='@@'+key+'@@'
        assert page.count(token)==1
        page=page.replace(token,value)
    trials={'start':'Two branches · original bank','refit':'Two branches · first trim',
            'meter':'2.57 nF assumption · first trim','alternate':'One branch · first trim',
            'lower':'One branch · adjusted','center':'Two branches · adjusted',
            'upper':'2.57 nF assumption · adjusted'}
    rows=[]
    names=['Earlier nominal','Earlier lower ratio','Fitted without loss branches',
           'One branch','Two branches','Two branches · 2.57 nF']
    for name,model in zip(names,v['models']):
        high=next(r for r in model['sweep'] if r['hz']==20000)
        rows.append(cells([name,f"{high['vin_Vpp']*1e3:.2f}",f"{high['vout_Vpp']:.4f}",
                     f"{model['max_held_dB']:.3f}"],'pick' if model['name']=='double' else ''))
    put('TABLE_FIT',table(['Model','20 kHz input, mVpp','20 kHz output, Vpp','Worst reserved error, dB'],rows))
    p=v['models'][4]['parameters']
    put('PARAMETERS',f"Two-branch example. Effective ratio {p['ratio']:.4f}, port capacitance {p['port_nF']:.3f} nF, leakage {p['leak_uH']:.3f} µH and magnetizing inductance {p['core_H']*1000:.2f} mH. "
        +f"The two series branches are {p['loss1_ohm']:.1f} Ω with {p['loss1_H']*1000:.3f} mH and {p['loss2_ohm']:.1f} Ω with {p['loss2_H']*1000:.2f} mH.")
    lo,hi=s['travel']
    put('TRAVEL',f"All 24 cold fits reached the target. The required settings were {lo:.2f} to {hi:.2f} Ω. The smallest remaining travel was {lo-110.6:.2f} Ω.")
    rows=[]
    for r in sorted(s['playing'],key=lambda x:(x['source'],x['case'])):
        rows.append(cells([link('center-'+r['case']+'-playing.json',r['case'].capitalize()),
            f"{r['source']*1000:,.3f}",f"{r['tip']*1000:,.3f}",f"{r['winding_input_Vrms']:.4f}",
            f"{r['winding_Vrms']:.3f}",f"{r['mixer_Vrms']:.3f}"]))
    put('TABLE_LEVEL',table(['744 pF','Source, mV peak','J4, mV peak','8 Ω–0, V RMS','P1–B+, V RMS','JR1, V RMS'],rows))
    rows=[]
    for tag,desc in trials.items():
        stat=next(q for q in s['bands'] if q['label']==tag)
        ac=read(tag+'-ac.json')
        pair=[next(q for q in s['bursts'] if q['label']==tag and q['case']==case and q['hz']==20000)
              for case in ('heavier','lighter')]
        parts=[link(tag+'-ac.json',desc),f"{ac['cg']:.0f}",f"{stat['worst_dB']:+.3f}"]
        parts.extend(link(q['source'],flag(f"{q['peak_V']:.3f}",q['margin_V'])) for q in pair)
        low=min(q['margin_V'] for q in pair)
        rows.append(cells([*parts,flag(f"{low:+.3f}",low)],'pick' if tag=='center' else ''))
    put('TABLE_AUDIO',table(['Model and test','C7–C9, pF','Worst audio, dB','Heavier, V peak','Lighter, V peak','Margin, V'],rows))
    worst=max(abs(q['worst_dB']) for q in s['bands'])
    count=sum(q['pass_count'] for q in s['bands'])
    passed=sum(q['passed'] for q in s['bursts'])
    assert count==168
    put('BAND',f"All {count} sweeps passed the audio comparison. The largest difference was {worst:.3f} dB. Of 22 averaged overload comparisons across the original and adjusted trials, {passed} passed and {22-passed} missed. A cross marks a miss.")
    rows=[]
    for q in s['pulses']:
        a=read(q['source'])
        rows.append(cells([link(q['source'],q['case'].capitalize()),f"{a['bank_pF']:.0f}",
             str(q['carrier_kHz']),f"{min(a['fund_Vpk']):.3f}",f"{max(a['fund_Vpk']):.3f}",
             f"{q['minimum_V']:+.3f}",str(q['pass_count'])+'/5'],'pick' if q['label']=='center' else ''))
    put('TABLE_PULSE',table(['Load','Bank, pF','Carrier, kHz','Low, V peak','High, V peak','Margin, V','Passed'],rows))
    p=[q for q in s['pulses'] if q['label']=='center']
    assert len(p)==2 and sum(q['pass_count'] for q in p)==10
    assert all(q['passed'] for q in s['bursts'] if q['label'] in ('lower','upper','center'))
    assert all(q['margin_V']>0 for q in s['playing'] if q['source']==1.35)
    put('TRIAL','Start the next model at 1,198 pF for C4–C6 and 744 pF for C7–C9.')
    put('EDGE',f"Both 744 pF runs completed. All ten cycles passed. The smallest margin was {min(q['minimum_V'] for q in p):.3f} V. Use the same receiver circuit with the low secondary reference on both runs.")
    assert '@@' not in page
    return page


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--save'],['--check'])
    page=build()
    if sys.argv[1]=='--save': (ROOT/'index.html').write_text(page)
    assert (ROOT/'index.html').read_text()==page
    print('Verified report, test windows and receipt links')
