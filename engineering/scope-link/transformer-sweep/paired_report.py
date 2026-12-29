"""Compile the December 27 comparison from the verified Scope Link exports."""
import csv
import json
from pathlib import Path
import sys

HERE=Path(__file__).parent


def read(path):
    with path.open() as f:
        return [{k:(v if k in ('step','drop_1dB','output_run') else float(v))
                 for k,v in r.items()} for r in csv.DictReader(f)]


def name(hz):
    return '1 kHz' if hz==1000 else f'{int(hz)} Hz'


def band(row):
    return (f"<tr><th>{name(row['hz'])}</th><td>{row['vin_rms']*1000:.2f}</td><td>{row['vout_rms']:.3f}</td>"
            f"<td>{row['top_gain']:.2f}×</td><td>{row['top_dB']:+.2f}</td>"
            f"<td>{row['min_dB']:+.2f}</td><td>{row['top_vs_return_dB']:+.2f}</td></tr>")


def table(group):
    hz=group[0]['hz']
    table=f'<details id="f{int(hz)}"><summary>{name(hz)} · Seven matched levels</summary>'
    table+='<div class="scroller"><table><thead><tr><th>Setting<br>mVpp</th><th>Input<br>mV RMS</th><th>Output<br>V RMS</th><th>Gain</th><th>Change<br>dB</th><th>Raw check<br>dB</th><th>Captures</th></tr></thead><tbody>'
    for pos,row in enumerate(group):
        stem=row['step']
        label=str(int(row['mVpp']))+(' return' if pos==6 else '')
        out='../five-tones/'+row['output_run']+'/'+stem
        table+=(f'<tr><th>{label}</th><td>{row["vin_rms"]*1000:.2f}</td><td>{row["vout_rms"]:.4f}</td>'
                f'<td>{row["gain"]:.3f}×</td><td>{row["change_dB"]:+.3f}</td><td>{row["raw_change_dB"]:+.3f}</td>'
                f'<td><a href="{stem}-1.png">In 1</a> · <a href="{stem}-2.png">2</a> / '
                f'<a href="{out}-1.png">Out 1</a> · <a href="{out}-2.png">2</a></td></tr>')
    return table+'</tbody></table></div></details>'


def build(root):
    points=read(root/'matched.csv')
    bands=read(root/'summary.csv')
    top,bass=bands[0],bands[-1]
    groups=[[r for r in points if r['hz']==b['hz']] for b in bands]
    assert [b['hz'] for b in bands]==[1000,200,82,40,20]
    assert all(len(group)==7 for group in groups)
    assert abs(top['vout_rms']-3.98953)<.00001
    assert all(b['drop_1dB']=='False' and b['min_raw_dB']>-1 for b in bands), 'Review compression finding'
    assert all(-1<r['change_dB']<1 and -1<r['out_track_dB']<4 and -1<r['in_track_dB']<4
               for group in groups for r in group[:6]), 'Review chart limits'
    common=(HERE/'five-reader.html').read_text().split('<h1>')[0]
    common=common.replace('Five frequencies | Effects return drive test','T05 | Measured winding gain')
    common=common.replace('</style>', '''
.buttons{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0}
button{font:600 15px/1.4 -apple-system,Arial,sans-serif;padding:9px 16px;background:white;color:#17334d;border:1px solid #8ba0b6;border-radius:6px;cursor:pointer}
button[aria-pressed="true"]{background:#12607a;color:white;border-color:#12607a}
button:focus-visible{outline:3px solid #bc6304;outline-offset:2px}
</style>''')
    html=common+(HERE/'paired-reader.html').read_text()
    vals=dict(headline='No 1 dB gain loss appeared at any of the five frequencies.',
        topout=f"{top['vout_rms']:.2f}",topin=f"{top['vin_rms']*1000:.2f}",gain=f"{top['top_gain']:.2f}",
        preciseout=f"{top['vout_rms']:.6f}",precisein=f"{top['vin_rms']:.6f}",
        n=str(int(sum(r['input_displays'] for r in points))),
        raw=f"{max(abs(r['change_dB']-r['raw_change_dB']) for r in points):.3f}",
        rows=''.join(map(band,bands)),tables=''.join(map(table,groups)),
        data=json.dumps(groups,separators=(',',':'),allow_nan=False),
        bass=(f"At 20 Hz the output rose by {bass['out_track_dB']:+.2f} dB relative to the setting. "
              f"The input accounted for {bass['in_track_dB']:+.2f} dB. The gain changed by {bass['top_dB']:+.2f} dB."))
    vals['return']=f"{max(abs(b['return_dB']) for b in bands):.3f}"
    for k,v in vals.items():
        html=html.replace('@@'+k+'@@',v)
    assert '@@' not in html
    (root/'index.html').write_text(html)


if __name__=='__main__':
    build(Path(sys.argv[1]))

