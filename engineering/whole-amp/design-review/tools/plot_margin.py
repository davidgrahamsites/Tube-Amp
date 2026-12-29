"""Plot the recalibrated stress cases and verify all eight half-step controls."""
from html import escape
import json
from native_checks import OUT


def load(name):
    return json.loads((OUT/(name+'.json')).read_text())['rows']


def value(row):
    return row['tone']['JR1']['fundamental_Vpk']


def main():
    first,second=load('transients'),load('limits')
    controls=[row for row in first if row['case']['series']=='timing']
    fine=[row for row in first if row['case']['series']=='refinement']
    reference=first[0]['tone']['reference_Vpk']
    deltas=[]
    for row in controls:
        c=row['case']
        a,b=c['feedback_pF'],c['ground_pF']
        repeat=[x for x in fine if x['case']['feedback_pF']==a and x['case']['ground_pF']==b]
        repeat.extend(x for x in second if x['case']['group']=='refinement' and
                      abs(a-1500*(1+x['case']['signed_pct']/100))<1e-7 and
                      abs(b-820*(1+x['case']['signed_pct']/100))<1e-7)
        check,=repeat
        assert check['case']['R616_ohm']==c['R616_ohm']
        assert check['tone']['max_step_s']==row['tone']['max_step_s']/2
        assert row['tone']['signed_margin_V']*check['tone']['signed_margin_V']>0
        deltas.append(abs(value(check)-value(row)))
    assert len(deltas)==8 and max(deltas)<.001
    for row in first+second:
        a=row['tone']
        assert abs(a['JR1']['harmonics_2to10_percent']-a['coherent_metrics']['THD_pct'])<1e-8
    groups=[
        ('5% pair',controls[:4]),('2% pair',controls[4:]),
        ('2% and other parts',second[4:6]),('2% plus drift',second[6:8]),('1% plus drift',second[8:10]),
        ('JR1 with 12 pF',[second[10]]),('JR1 with 100 pF',[second[11]])]
    lines=['<svg xmlns="http://www.w3.org/2000/svg" width="1020" height="575" viewBox="0 0 1020 575" font-family="Arial,sans-serif"><title>JR1 fundamental at 20 kHz</title><rect width="100%" height="100%" fill="#f5f8fc"/>']
    def x(v):
        return 245+(v-118)*32
    def text(t,u,v,col='#153452',size=21,anchor='start'):
        lines.append(f'<text x="{u:.2f}" y="{v}" font-size="{size}" fill="{col}" font-weight="600" text-anchor="{anchor}">{escape(t)}</text>')
    text('Return level at 20 kHz',22,39,size=28)
    text('1.35 V peak at the pedal source',990,38,size=19,anchor='end')
    lo,hi=reference
    lines.append(f'<rect x="{x(lo)}" y="91" width="{x(hi)-x(lo)}" height="359" fill="#d6eafa"/>')
    text('124.67 to 134.04 V peak',x((lo+hi)/2),77,'#194772',19,'middle')
    for tick in range(118,141,2):
        lines.append(f'<path d="M{x(tick)} 91 v359" stroke="#c2d1e0" stroke-width="1.5"/>')
        text(str(tick),x(tick),480,'#476078',17,'middle')
    for i,(label,rows) in enumerate(groups):
        y=119+i*50
        text(label,23,y+6,size=20)
        for row in rows:
            v=value(row)
            color='#17669d' if lo<=v<=hi else '#b63929'
            lines.append(f'<circle cx="{x(v)}" cy="{y}" r="8.5" fill="{color}" stroke="#fff" stroke-width="2"/>')
    text('Blue dots fall inside the shaded reference window. Red dots fall outside.',22,523,size=20)
    text('The last two cases keep the same trim and use a 10 MΩ virtual load.',22,553,'#476078',18)
    (OUT/'margin.svg').write_text('\n'.join(lines)+'\n</svg>\n')
    summary=dict(runs=len(first)+len(second),max_half_step_change_Vpk=max(deltas),
        max_change_last_two_cycles_V=max(r['tone']['JR1']['last_cycle_change_V'] for r in first+second),
        extremes_Vpk={name:[min(map(value,r)),max(map(value,r))] for name,r in groups},reference_Vpk=reference,
        hardware_verified=False)
    (OUT/'margin.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(summary)


if __name__=='__main__':
    main()
