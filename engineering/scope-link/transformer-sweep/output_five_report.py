"""Generate the offline T05 report only from a verified FB-486 record."""
import csv
from pathlib import Path
import sys

COLORS=['#65dcfa','#f8ba71','#ad9afe','#f48bb8','#63ddbd']


def plot(data):
    lines=['<svg viewBox="0 0 912 422" role="img" aria-label="Voltage change relative to proportional tracking, at each of the five frequencies">']
    def label(x,y,title,ink='#deecff',anchor='middle'):
        lines.append(f'<text x="{x}" y="{y}" fill="{ink}" text-anchor="{anchor}" font-size="15">{title}</text>')
    lower=min(-1.2,min(float(p['db']) for p in data)-.2)
    upper=max(1.2,max(float(p['db']) for p in data)+.28)
    x=lambda i:82+(float(i)-200)*.966
    y=lambda v:342-274*(float(v)-lower)/(upper-lower)
    for mv in [200,358,500,710,850,1000]:
        lines.append(f'<path d="M{x(mv)} 62 V342" stroke="#293e58"/>')
        label(x(mv),369,str(mv))
    for tick in range(int(lower),int(upper)+1):
        stroke={0:'#92aeca',-1:'#fca398'}.get(tick,'#405670')
        lines.append(f'<path d="M82 {y(tick)} H855" stroke="{stroke}" stroke-dasharray="5 4"/>')
        label(64,y(tick)+5,('%+d'%tick).replace('-','−') if tick else '0',anchor='end')
    label(43,54,'dB')
    label(460,401,'Generator setting in mVpp')
    label(837,y(-1)-9,'1 dB below proportional output','#ffc2b5','end')
    for j,hz in enumerate(['1000','200','82','40','20']):
        group=[p for p in data if p['hz']==hz and p['return_check']=='False']
        c=COLORS[j]
        left=95+j*160
        lines.append(f'<path d="M{left} 27 h25" stroke="{c}" stroke-width="4"/>')
        label(left+34,32,'1 kHz' if hz=='1000' else hz+' Hz',c,'start')
        xy=' '.join('%g,%g'%(x(p['mv']),y(p['db'])) for p in group)
        lines.append(f'<polyline points="{xy}" fill="none" stroke="{c}" stroke-width="2.8"/>')
        for p in group:
            lines.append(f"""<circle cx="{x(p['mv'])}" cy="{y(p['db'])}" r="4.3" fill="{c}"><title>{hz} Hz · {p['mv']} mVpp · {float(p['db']):+.2f} dB</title></circle>""")
    return ''.join(lines)+'</svg>'


def build(root):
    def read(name):
        first=list(csv.DictReader((root/'series'/name).open()))
        repeat=list(csv.DictReader((root/'bass'/name).open()))
        return [r for r in first if r['hz'] not in ('40','20')]+repeat
    data=read('points.csv')
    rows=read('summary.csv')
    assert [i['hz'] for i in rows]==['1000','200','82','40','20']
    summary=[]
    detail=[]
    for r in rows:
        hz=r['hz']
        vals=[p for p in data if p['hz']==hz]
        folder='bass' if hz in ('40','20') else 'series'
        name='1 kHz' if hz=='1000' else hz+' Hz'
        status='Drive ceiling' if r['highest_source_mVpp']=='1000' else r['flags']
        summary.append(f"""<tr><th scope="row"><a href="#f{hz}">{name}</a></th><td>{r['highest_source_mVpp']}</td>
        <td>{float(r['last_vpp']):.2f}</td><td>{float(r['last_vrms']):.3f}</td>
        <td>{float(r['relative_db']):+.2f}</td><td>{float(r['last_vs_500_db']):+.2f}</td><td>{float(r['last_vs_return_db']):+.2f}</td><td>{status}</td></tr>""")
        body=[]
        for p in vals:
            s=p['step']
            link=' · '.join(f'<a href="{folder}/{s}-{j}.png">View {j}</a>' for j in (1,2))
            stage='Repeat' if p['return_check']=='True' else 'Reference' if s.endswith('-1') else p['flags'] or 'Rising'
            body.append(f"""<tr><th scope="row">{p['mv']}</th><td>{float(p['vpp']):.3f}</td><td>{float(p['vrms']):.3f}</td>
            <td>{float(p['db']):+.3f}</td><td>{float(p['frame_spread_db']):.3f}</td><td>{stage}</td><td>{link}</td></tr>""")
        top=r['last_step']
        detail.append(f"""<details id="f{hz}" open><summary>{name} · {float(r['last_vpp']):.2f} Vpp at the last rising step</summary>
        <div class="views"><figure><img loading="lazy" src="{folder}/{hz}-1-1.png" alt="{name} reference"><figcaption>Reference · 200 mVpp</figcaption></figure>
        <figure><img loading="lazy" src="{folder}/{top}-1.png" alt="Highest tested drive at {name}"><figcaption>Highest drive · {r['highest_source_mVpp']} mVpp</figcaption></figure></div>
        <p><a href="{folder}/{hz}-idle.png">Idle screen</a> · {vals[0]['us']} µs/div · The last 200 mVpp check differed from the first by {float(r['return_db']):+.3f} dB.</p>
        <div class="scroller"><table><thead><tr><th>Set mVpp</th><th>Out Vpp</th><th>Out V RMS</th><th>Change dB</th><th>Pair spread dB</th><th>Step</th><th>Original screens</th></tr></thead>
        <tbody>{''.join(body)}</tbody></table></div></details>""")
    page=Path(__file__).with_name('five-reader.html').read_text()
    values=dict(table=''.join(summary),details=''.join(detail),chart=plot(data),steps=str(len(data)),
                frames=str(len(data)*2),power='%.3f'%max(float(r['pair_power_mW']) for r in rows),
                unique=str(sum(int(p['n']) for p in data)))
    for k,v in values.items():page=page.replace('@@'+k+'@@',v)
    assert '@@' not in page
    (root/'index.html').write_text(page)


if __name__=='__main__':build(Path(sys.argv[1]))
