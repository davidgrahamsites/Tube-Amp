"""Refresh the source-linked profile table. Keep the engineering judgment authored in HTML."""
from pathlib import Path
import argparse
import json

HERE = Path(__file__).resolve().parent
ORDER = ('quiet','half','clean','waves','drive')
LABEL = dict(quiet='Quiet', half='Half Clean', clean='Clean', waves='Clean', drive='Drive')


def table(d):
    def key(item):
        p = item[1]
        return ORDER.index(p['scheme']),p['line_V'],p['steps']
    output = []
    for name,p in sorted(d['profiles'].items(),key=key):
        w = p['windows'][-1]
        label = LABEL[p['scheme']]
        link = f'<a href="../evidence/loss-{name}.json">{label} · {p["line_V"]:g} V</a>'
        a,b = w['V5'],w['V6']
        data = [p['steps'], f"{p['drive_mVpk']:.3f}",f"{w['fundamental_W']:.3f}"]
        data += [f"{leg[n]:.3f}" for n in ('screen_terminal_W','plate_terminal_W','feed_resistor_W')
                 for leg in (a,b)]
        output.append('<tr><th scope="row">'+link+'</th>'+''.join(f'<td>{q}</td>' for q in data)+'</tr>')
    return '\n'.join(output)


def status(d):
    summary=d['summary']
    largest=summary['max_abs']['screen_terminal_W']
    pending=d['pending_runs']['pending']
    names=', '.join(f'{key.split("-")[1]} V {LABEL[key.split("-")[0]]}' for key in pending)
    future=f' Pending profiles include {names}.' if pending else ' All three follow-up profiles are included.'
    fault=next(row for row in d['branch']['budget']['rows'] if row['group']=='fault' and row['power_W']==20)
    outcome=summary['above_comparisons']
    setting=f"a gap of {fault['frozen_indicated_gap_V']:.2f} V" if fault['frozen_indicated_gap_V']>0 else 'no separation'
    return (f"The combined check includes {summary['profiles']} profiles and "
            f"{summary['tube_windows']} tube windows. The highest archived screen estimate is "
            f"{largest['magnitude']:.4f} W at {largest['side']} in "
            f"<code>{largest['profile']}</code> ending at {largest['end_s']:.1f} s. "
            f"Plate means exceeded 25 W in {outcome['plate']} windows. "
            f"Screen estimates including the correlation allowance exceeded 8 W in {outcome['screen']} windows. "
            f"The wider <a href=\"pin4.html#gap\">20 W feed check</a> now gives {setting} "
            f"between the two indicated limits."+future)


def paths(d):
    # The explicit choices retain the two 64-step high-line trials and the refined 220 V trace.
    profiles=['drive-132-64','drive-220-128','drive-242-64']
    runs=[d['power_paths'][k][-1] for k in profiles]
    assert all(w['end_s']==.9 for w in runs)
    rows=[]
    headings=[
      ('Supply paths',''),
      ('Reservoir charging','supply.reservoir.estimate_W'),
      ('Transformer center tap','plate_path.estimate_W'),
      ('Shared screen rail','supply.shared_screen_rail.estimate_W'),
      ('Screen regulator input','screen_path.regulator_input_W'),
      ('Regulator loss','screen_path.regulator_loss_W'),
      ('Two screen feeds','screen_path.estimate_W'),
      ('Terminal and resistor power',''),
      ('Both plates','plate_path.plate_terminal_W'),
      ('Both screens','screen_path.screen_terminal_W'),
      ('R41 and R42','screen_path.screen_resistor_W'),
      ('Winding resistance','plate_path.winding_copper_W'),
      ('R151 damper','plate_path.damper_W'),
      ('External 8 Ω output',''),
      ('1 kHz fundamental','load.fundamental_W'),
      ('All components','load.resistor_W')]
    for label,path in headings:
        if not path:
            rows.append(f'<tr class="group"><th colspan="4">{label}</th></tr>')
            continue
        values=[]
        for run in runs:
            q=run
            for token in path.split('.'):
                q=q[token]
            values.append(f'<td>{q:.3f}</td>')
        rows.append(f'<tr><th scope="row">{label}</th>'+''.join(values)+'</tr>')
    return '\n'.join(rows)


def levels(d):
    keys=['half-132-64','half-220-64','half-242-64']
    powers=[d['power_paths'][k][-1] for k in keys]
    pairs=[d['half_clean'][k]['windows'][-1] for k in keys]
    assert all(q['end_s']==.9 for q in powers+pairs)
    output=[]
    def append(label,values,unit=''):
        cells=''.join(f'<td>{v:.2f}%</td>' if unit=='%' else f'<td>{v:.3f}</td>' for v in values)
        output.append(f'<tr><th scope="row">{label}</th>'+cells+'</tr>')
    append('Reservoir estimate, W',[q['supply']['reservoir']['estimate_W'] for q in powers])
    append('Center tap estimate, W',[q['plate_path']['estimate_W'] for q in powers])
    for label,name in [('Both plates','plate_terminal_W'),('Both screens','screen_terminal_W'),
                       ('R41 and R42','screen_resistor_W'),('8 Ω load','resistor_W')]:
        append(label+', W',[q[name]['half_W'] for q in pairs])
        append(label+' as % of Clean',[q[name]['retained_pct'] for q in pairs],'%')
    return '\n'.join(output)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--verify',action='store_true')
    opts=ap.parse_args()
    page=HERE/'index.html'
    original=page.read_text()
    before,remaining=original.split('<!-- begin-profiles -->')
    _,after=remaining.split('<!-- end-profiles -->')
    baseline=json.loads((HERE/'evidence/review.json').read_text())
    current=json.loads((HERE/'evidence/current.json').read_text())
    assert not current['profiles'].keys() & baseline['profiles'].keys()
    baseline['profiles'].update(current['profiles'])
    assert len(baseline['profiles'])==current['summary']['profiles']
    rows=table(baseline)
    out=before+'<!-- begin-profiles -->\n'+rows+'\n<!-- end-profiles -->'+after
    prefix,remaining=out.split('<!-- begin-totals -->')
    _,suffix=remaining.split('<!-- end-totals -->')
    out=prefix+'<!-- begin-totals -->'+status(current)+'<!-- end-totals -->'+suffix
    if opts.verify:
        if out!=original:
            raise SystemExit('Stale EL34 profile table')
    else:
        page.write_text(out)
    rail_page=HERE/'rails.html'
    original=rail_page.read_text()
    start,stop='<!-- begin-rails -->','<!-- end-rails -->'
    left,rest=original.split(start)
    _,right=rest.split(stop)
    updated=left+start+'\n'+paths(current)+'\n'+stop+right
    start,stop='<!-- begin-levels -->','<!-- end-levels -->'
    left,rest=updated.split(start)
    _,right=rest.split(stop)
    updated=left+start+'\n'+levels(current)+'\n'+stop+right
    if opts.verify:
        if updated!=original:
            raise SystemExit('Stale supply comparison table')
    else:
        rail_page.write_text(updated)
    print(len(rows.splitlines()),'profile rows')


if __name__=='__main__':
    main()
